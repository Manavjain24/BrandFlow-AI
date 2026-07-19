"""API tests for FR-APPR-1…8 (AC-APPR-1/2): the transition matrix, versions,
history, and comments."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ActivityLog
from app.models.enums import ContentStatus
from app.services.state_machine import TRANSITIONS

BRANDS = "/api/v1/brands"

BRAND_CORE = {
    "name": "Lumen Coffee",
    "industry": "F&B",
    "target_audience": "Professionals",
    "tone_of_voice": "Warm",
}


def _signup(client: TestClient, email: str, name: str = "Someone") -> dict:
    response = client.post(
        "/api/v1/auth/signup",
        json={"name": name, "email": email, "password": "test-pass-42"},
    )
    body = response.json()
    return {"token": body["access_token"], "id": body["user"]["id"], "email": email}


def _auth(user: dict) -> dict:
    return {"Authorization": f"Bearer {user['token']}"}


def _team(client: TestClient) -> tuple[str, dict, dict, dict]:
    admin = _signup(client, "admin@example.com", "Admin")
    manager = _signup(client, "manager@example.com", "Manager")
    creator = _signup(client, "creator@example.com", "Creator")
    brand = client.post(BRANDS, json=BRAND_CORE, headers=_auth(admin)).json()
    for user, role in [(manager, "manager"), (creator, "creator")]:
        client.post(
            f"{BRANDS}/{brand['id']}/members",
            json={"email": user["email"], "role": role},
            headers=_auth(admin),
        )
    return brand["id"], admin, manager, creator


def _create(client: TestClient, brand_id: str, user: dict, **overrides) -> dict:
    payload = {
        "title": "Launch post",
        "body": "Body copy",
        "content_type": "evergreen",
        **overrides,
    }
    return client.post(
        f"{BRANDS}/{brand_id}/content", json=payload, headers=_auth(user)
    ).json()


def _move(client: TestClient, content_id: str, user: dict, to_status: str, **extra):
    return client.post(
        f"/api/v1/content/{content_id}/transitions",
        json={"to_status": to_status, **extra},
        headers=_auth(user),
    )


def _future() -> str:
    return (datetime.now(UTC) + timedelta(days=1)).isoformat()


# ---------------------------------------------------------------- happy path

def test_full_happy_path_draft_to_published(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    content = _create(client, brand_id, creator)

    submitted = _move(client, content["id"], creator, "in_review")
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "in_review"

    approved = _move(client, content["id"], manager, "approved")
    assert approved.status_code == 200

    published = _move(client, content["id"], manager, "published")
    assert published.status_code == 200
    assert published.json()["published_at"] is not None

    history = client.get(
        f"/api/v1/content/{content['id']}/events", headers=_auth(creator)
    ).json()
    assert [(e["from_status"], e["to_status"], e["actor_name"]) for e in history] == [
        ("draft", "in_review", "Creator"),
        ("in_review", "approved", "Manager"),
        ("approved", "published", "Manager"),
    ]


def test_schedule_then_publish(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    content = _create(client, brand_id, creator)
    _move(client, content["id"], creator, "in_review")
    _move(client, content["id"], manager, "approved")

    no_date = _move(client, content["id"], manager, "scheduled")
    assert no_date.status_code == 400

    past = _move(client, content["id"], manager, "scheduled", scheduled_for="2020-01-01T00:00:00Z")
    assert past.status_code == 400

    scheduled = _move(client, content["id"], manager, "scheduled", scheduled_for=_future())
    assert scheduled.status_code == 200
    assert scheduled.json()["scheduled_for"] is not None

    published = _move(client, content["id"], manager, "published")
    assert published.status_code == 200


# ---------------------------------------------------------------- permissions

def test_creator_cannot_review_manager_cannot_be_bypassed(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    content = _create(client, brand_id, creator)
    _move(client, content["id"], creator, "in_review")

    for decision in ("approved", "revision_requested", "rejected"):
        denied = _move(client, content["id"], creator, decision, note="self-serve")
        assert denied.status_code == 403, decision


def test_only_author_or_manager_submits(client: TestClient) -> None:
    brand_id, admin, manager, creator = _team(client)
    other = _signup(client, "other@example.com", "Other")
    client.post(
        f"{BRANDS}/{brand_id}/members",
        json={"email": other["email"], "role": "creator"},
        headers=_auth(admin),
    )
    content = _create(client, brand_id, creator)

    assert _move(client, content["id"], other, "in_review").status_code == 403
    assert _move(client, content["id"], manager, "in_review").status_code == 200


# ---------------------------------------------------------------- notes & validation

def test_revision_and_rejection_require_notes(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    content = _create(client, brand_id, creator)
    _move(client, content["id"], creator, "in_review")

    missing = _move(client, content["id"], manager, "revision_requested")
    blank = _move(client, content["id"], manager, "rejected", note="   ")
    assert missing.status_code == 400
    assert blank.status_code == 400

    ok = _move(client, content["id"], manager, "revision_requested", note="Tighten the CTA")
    assert ok.status_code == 200


def test_submit_requires_body_and_live_trend_window(client: TestClient) -> None:
    brand_id, _, _, creator = _team(client)

    empty = _create(client, brand_id, creator, body="   ")
    assert _move(client, empty["id"], creator, "in_review").status_code == 400

    trend = _create(
        client,
        brand_id,
        creator,
        content_type="trend",
        expiry_at=(datetime.now(UTC) + timedelta(seconds=2)).isoformat(),
    )
    # Let the trend window lapse, then submission must fail.
    import time

    time.sleep(2.5)
    assert _move(client, trend["id"], creator, "in_review").status_code == 400


# ---------------------------------------------------------------- transition matrix

ALL_STATUSES = [s.value for s in ContentStatus]


@pytest.mark.parametrize("target", ALL_STATUSES)
def test_matrix_from_draft(client: TestClient, target: str) -> None:
    brand_id, _, manager, creator = _team(client)
    content = _create(client, brand_id, creator)

    response = _move(
        client, content["id"], manager, target, note="n", scheduled_for=_future()
    )
    if ("draft", target) in TRANSITIONS:
        assert response.status_code == 200, target
    else:
        assert response.status_code == 409, target
        assert response.json()["error"]["code"] == "conflict"


def test_rejected_and_published_are_terminal(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)

    rejected = _create(client, brand_id, creator, title="Doomed")
    _move(client, rejected["id"], creator, "in_review")
    _move(client, rejected["id"], manager, "rejected", note="Off-brand")
    for target in ALL_STATUSES:
        if target == "rejected":
            continue
        assert _move(client, rejected["id"], manager, target, note="n").status_code == 409

    published = _create(client, brand_id, creator, title="Shipped")
    _move(client, published["id"], creator, "in_review")
    _move(client, published["id"], manager, "approved")
    _move(client, published["id"], manager, "published")
    for target in ALL_STATUSES:
        if target == "published":
            continue
        assert _move(client, published["id"], manager, target, note="n").status_code == 409


# ---------------------------------------------------------------- versions (FR-APPR-7)

def test_each_submission_snapshots_a_version(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    content = _create(client, brand_id, creator, title="V1 title", body="V1 body")

    _move(client, content["id"], creator, "in_review")
    _move(client, content["id"], manager, "revision_requested", note="Rework")

    client.patch(
        f"/api/v1/content/{content['id']}",
        json={"title": "V2 title", "body": "V2 body"},
        headers=_auth(creator),
    )
    _move(client, content["id"], creator, "in_review")

    versions = client.get(
        f"/api/v1/content/{content['id']}/versions", headers=_auth(creator)
    ).json()
    assert [(v["version_number"], v["title"]) for v in versions] == [
        (2, "V2 title"),
        (1, "V1 title"),
    ]

    # Snapshots are immutable — v1 keeps the original copy.
    v1 = client.get(
        f"/api/v1/content/{content['id']}/versions/{versions[1]['id']}",
        headers=_auth(creator),
    ).json()
    assert v1["body"] == "V1 body"


def test_editing_is_locked_in_review_and_after_approval(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    content = _create(client, brand_id, creator)
    _move(client, content["id"], creator, "in_review")

    locked = client.patch(
        f"/api/v1/content/{content['id']}", json={"title": "Nope"}, headers=_auth(creator)
    )
    assert locked.status_code == 409

    _move(client, content["id"], manager, "revision_requested", note="Rework")
    unlocked = client.patch(
        f"/api/v1/content/{content['id']}", json={"title": "Reworked"}, headers=_auth(creator)
    )
    assert unlocked.status_code == 200


# ---------------------------------------------------------------- available transitions

def test_available_transitions_reflect_role(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    content = _create(client, brand_id, creator)

    as_creator = client.get(f"/api/v1/content/{content['id']}", headers=_auth(creator)).json()
    assert as_creator["available_transitions"] == ["in_review"]

    _move(client, content["id"], creator, "in_review")

    as_creator = client.get(f"/api/v1/content/{content['id']}", headers=_auth(creator)).json()
    assert as_creator["available_transitions"] == []

    as_manager = client.get(f"/api/v1/content/{content['id']}", headers=_auth(manager)).json()
    assert sorted(as_manager["available_transitions"]) == [
        "approved",
        "rejected",
        "revision_requested",
    ]


# ---------------------------------------------------------------- comments (FR-APPR-6)

def test_comments_thread(client: TestClient, db_session: Session) -> None:
    brand_id, _, manager, creator = _team(client)
    content = _create(client, brand_id, creator)

    first = client.post(
        f"/api/v1/content/{content['id']}/comments",
        json={"body": "Can we punch up the hook?"},
        headers=_auth(manager),
    )
    assert first.status_code == 201
    client.post(
        f"/api/v1/content/{content['id']}/comments",
        json={"body": "On it."},
        headers=_auth(creator),
    )

    thread = client.get(
        f"/api/v1/content/{content['id']}/comments", headers=_auth(creator)
    ).json()
    assert [(c["author_name"], c["body"]) for c in thread] == [
        ("Manager", "Can we punch up the hook?"),
        ("Creator", "On it."),
    ]

    # Comments land in the activity log (FR-LOG-1).
    actions = db_session.scalars(select(ActivityLog.action)).all()
    assert actions.count("comment.added") == 2

    outsider = _signup(client, "outsider@example.com")
    denied = client.post(
        f"/api/v1/content/{content['id']}/comments",
        json={"body": "Let me in"},
        headers=_auth(outsider),
    )
    assert denied.status_code == 404


# ---------------------------------------------------------------- concurrency

def test_stale_transition_loses_the_race(client: TestClient, db_session: Session) -> None:
    """Two reviewers act on the same item: the second write must 409, not
    silently duplicate or contradict the first (compare-and-swap on status)."""
    import uuid as uuid_mod

    from app.models import BrandMember, ContentItem
    from app.schemas.workflow import TransitionRequest
    from app.services import workflow_service

    brand_id, _admin, manager, creator = _team(client)
    item = _create(client, brand_id, creator)
    _move(client, item["id"], creator, "in_review")

    content = db_session.get(ContentItem, uuid_mod.UUID(item["id"]))
    membership = db_session.get(
        BrandMember, (uuid_mod.UUID(brand_id), uuid_mod.UUID(manager["id"]))
    )

    # Reviewer B wins the race: the row moves to rejected underneath us...
    from sqlalchemy import update

    db_session.execute(
        update(ContentItem)
        .where(ContentItem.id == content.id)
        .values(status="rejected")
        .execution_options(synchronize_session=False)
    )
    # ...while reviewer A still holds the stale in_review read.
    content.status = "in_review"

    from app.core.errors import ConflictError

    with pytest.raises(ConflictError):
        workflow_service.perform_transition(
            db_session, content, membership, TransitionRequest(to_status="approved")
        )
