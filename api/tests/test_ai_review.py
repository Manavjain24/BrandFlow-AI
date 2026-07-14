"""Tests for the advisory AI brand review (FR-AI-1..4)."""

import pytest
from fastapi.testclient import TestClient

from app.models import Brand
from app.services import ai_provider, ai_review
from app.services.ai_review import cta_finding, flesch_reading_ease, forbidden_word_findings

BRANDS = "/api/v1/brands"

BRAND_CORE = {
    "name": "Lumen",
    "industry": "F&B",
    "target_audience": "Pros",
    "tone_of_voice": "Warm",
}


def _signup(client: TestClient, email: str, name: str = "User") -> dict:
    body = client.post(
        "/api/v1/auth/signup",
        json={"name": name, "email": email, "password": "test-pass-42"},
    ).json()
    return {"token": body["access_token"], "id": body["user"]["id"], "email": email}


def _auth(user: dict) -> dict:
    return {"Authorization": f"Bearer {user['token']}"}


def _brand(client: TestClient, **overrides) -> tuple[str, dict]:
    admin = _signup(client, "admin@example.com", "Admin")
    brand = client.post(
        BRANDS, json={**BRAND_CORE, **overrides}, headers=_auth(admin)
    ).json()
    return brand["id"], admin


def _create_and_submit(client: TestClient, brand_id: str, user: dict, **content) -> dict:
    payload = {
        "title": "Autumn drop",
        "body": "Our new blend is here. Taste the difference this season with us.",
        "content_type": "evergreen",
        **content,
    }
    item = client.post(
        f"{BRANDS}/{brand_id}/content", json=payload, headers=_auth(user)
    ).json()
    client.post(
        f"/api/v1/content/{item['id']}/transitions",
        json={"to_status": "in_review"},
        headers=_auth(user),
    )
    return item


# ---------------------------------------------------------------- pure functions

def test_flesch_reading_ease_range() -> None:
    simple = flesch_reading_ease("The cat sat. The dog ran. We had fun.")
    assert simple is not None and 0 <= simple <= 100
    assert flesch_reading_ease("") is None


def test_forbidden_word_findings_word_boundary() -> None:
    brand = Brand(
        name="B", industry="i", target_audience="a", tone_of_voice="t",
        forbidden_words=["cheap"], preferred_ctas=[], created_by=None,
    )
    hits = forbidden_word_findings("Not cheap at all", "Very cheap deal", brand)
    assert len(hits) == 1
    assert hits[0]["value"] == "cheap"
    # substring-only should not match
    assert forbidden_word_findings("cheaply made", "affordable", brand) == []


def test_cta_finding_flags_missing_preferred_cta() -> None:
    brand = Brand(
        name="B", industry="i", target_audience="a", tone_of_voice="t",
        forbidden_words=[], preferred_ctas=["Shop now"], created_by=None,
    )
    assert cta_finding("Buy today", brand)["type"] == "missing_cta"
    assert cta_finding("Please shop now!", brand) is None
    brand.preferred_ctas = []
    assert cta_finding("anything", brand) is None


# ---------------------------------------------------------------- review on submit

def test_review_runs_on_submit_with_scores(client: TestClient) -> None:
    brand_id, admin = _brand(client)
    item = _create_and_submit(client, brand_id, admin)

    review = client.get(
        f"/api/v1/content/{item['id']}/ai-review", headers=_auth(admin)
    ).json()
    assert review["status"] == "complete"
    scores = review["scores"]
    assert all(
        0 <= scores[k] <= 100
        for k in ("brand_consistency", "originality", "tone_match", "audience_match")
    )
    assert scores["readability"] is not None  # deterministic


def test_forbidden_word_flagged_even_though_advisory(client: TestClient) -> None:
    brand_id, admin = _brand(client, forbidden_words=["cheap"])
    item = _create_and_submit(
        client, brand_id, admin, body="Get it cheap while stocks last, friends."
    )

    review = client.get(
        f"/api/v1/content/{item['id']}/ai-review", headers=_auth(admin)
    ).json()
    flagged = [f for f in review["findings"] if f["type"] == "forbidden_word"]
    assert flagged and flagged[0]["value"] == "cheap"


def test_review_is_advisory_provider_failure_never_blocks(
    client: TestClient, monkeypatch
) -> None:
    """FR-AI-3: a broken provider must not stop submission, and deterministic
    findings + readability must still be present."""

    class BoomProvider:
        name = "boom"

        def score(self, *args, **kwargs):
            raise RuntimeError("LLM down")

    monkeypatch.setattr(ai_provider, "active_provider", BoomProvider())

    brand_id, admin = _brand(client, forbidden_words=["cheap"])
    # Submission still succeeds (transition returns 200).
    item = client.post(
        f"{BRANDS}/{brand_id}/content",
        json={
            "title": "Deal",
            "body": "A cheap and cheerful offer for everyone to enjoy today.",
            "content_type": "evergreen",
        },
        headers=_auth(admin),
    ).json()
    submitted = client.post(
        f"/api/v1/content/{item['id']}/transitions",
        json={"to_status": "in_review"},
        headers=_auth(admin),
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "in_review"

    review = client.get(
        f"/api/v1/content/{item['id']}/ai-review", headers=_auth(admin)
    ).json()
    assert review["status"] == "failed"
    assert review["error"]
    assert review["scores"]["brand_consistency"] is None
    # Deterministic value survives.
    assert review["scores"]["readability"] is not None
    assert any(f["type"] == "forbidden_word" for f in review["findings"])


def test_resubmission_reviews_new_version(client: TestClient) -> None:
    brand_id, admin = _brand(client)
    item = _create_and_submit(client, brand_id, admin)
    content_id = item["id"]

    client.post(
        f"/api/v1/content/{content_id}/transitions",
        json={"to_status": "revision_requested", "note": "Redo"},
        headers=_auth(admin),
    )
    client.patch(
        f"/api/v1/content/{content_id}",
        json={"body": "A completely rewritten body with different words entirely."},
        headers=_auth(admin),
    )
    client.post(
        f"/api/v1/content/{content_id}/transitions",
        json={"to_status": "in_review"},
        headers=_auth(admin),
    )

    versions = client.get(
        f"/api/v1/content/{content_id}/versions", headers=_auth(admin)
    ).json()
    assert len(versions) == 2
    # Each version has its own review.
    for version in versions:
        review = client.get(
            f"/api/v1/content/{content_id}/versions/{version['id']}/ai-review",
            headers=_auth(admin),
        )
        assert review.status_code == 200


def test_retry_endpoint_reruns(client: TestClient) -> None:
    brand_id, admin = _brand(client)
    item = _create_and_submit(client, brand_id, admin)

    retried = client.post(
        f"/api/v1/content/{item['id']}/ai-review/retry", headers=_auth(admin)
    )
    assert retried.status_code == 200
    assert retried.json()["status"] == "complete"


def test_review_hidden_from_non_members(client: TestClient) -> None:
    brand_id, admin = _brand(client)
    item = _create_and_submit(client, brand_id, admin)
    outsider = _signup(client, "outsider@example.com")

    denied = client.get(
        f"/api/v1/content/{item['id']}/ai-review", headers=_auth(outsider)
    )
    assert denied.status_code == 404


def test_run_review_never_raises_unit(db_session) -> None:
    """Direct unit check that the orchestration swallows provider errors."""

    class BoomProvider:
        name = "boom"

        def score(self, *args, **kwargs):
            raise ValueError("nope")

    from app.models import ContentItem, ContentVersion, User
    from app.models.enums import ContentType

    user = User(email="u@example.com", password_hash="x", name="U")
    db_session.add(user)
    db_session.flush()
    brand = Brand(
        name="B", industry="i", target_audience="a", tone_of_voice="t",
        forbidden_words=["bad"], preferred_ctas=[], created_by=user.id,
    )
    db_session.add(brand)
    db_session.flush()
    content = ContentItem(
        brand_id=brand.id, title="T", body="This is bad copy.",
        content_type=ContentType.EVERGREEN.value, created_by=user.id,
    )
    db_session.add(content)
    db_session.flush()
    version = ContentVersion(
        content_id=content.id, version_number=1, title="T",
        body="This is bad copy.", created_by=user.id,
    )
    db_session.add(version)
    db_session.flush()

    review = ai_review.run_review(db_session, brand.id, version, provider=BoomProvider())
    assert review.status == "failed"
    assert any(f["type"] == "forbidden_word" for f in review.findings)


@pytest.mark.parametrize("body,expect_cta_flag", [
    ("Grab yours now with a click", True),   # no preferred CTA present
    ("Please taste the difference today", False),  # preferred CTA present
])
def test_cta_flag_reflects_preferred_ctas(
    client: TestClient, body: str, expect_cta_flag: bool
) -> None:
    brand_id, admin = _brand(client, preferred_ctas=["Taste the difference"])
    item = _create_and_submit(client, brand_id, admin, body=body)
    review = client.get(
        f"/api/v1/content/{item['id']}/ai-review", headers=_auth(admin)
    ).json()
    has_flag = any(f["type"] == "missing_cta" for f in review["findings"])
    assert has_flag is expect_cta_flag
