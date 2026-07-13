"""API tests for trend priority, escalation, and expiry (FR-TREND-2/3/4/5)."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ActivityLog, ContentItem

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


def _brand(client: TestClient) -> tuple[str, dict]:
    admin = _signup(client, "admin@example.com", "Admin")
    brand = client.post(BRANDS, json=BRAND_CORE, headers=_auth(admin)).json()
    return brand["id"], admin


def _create(client: TestClient, brand_id: str, user: dict, **overrides) -> dict:
    payload = {"title": "Post", "body": "Body", "content_type": "evergreen", **overrides}
    return client.post(
        f"{BRANDS}/{brand_id}/content", json=payload, headers=_auth(user)
    ).json()


def _hours(h: float) -> str:
    return (datetime.now(UTC) + timedelta(hours=h)).isoformat()


# ---------------------------------------------------------------- priority scores & sort

def test_priority_scores_on_list(client: TestClient) -> None:
    brand_id, admin = _brand(client)
    _create(client, brand_id, admin, title="Evergreen")
    _create(client, brand_id, admin, title="Campaign", content_type="campaign")
    _create(client, brand_id, admin, title="Fresh", content_type="trend", expiry_at=_hours(200))
    _create(client, brand_id, admin, title="Urgent", content_type="trend", expiry_at=_hours(6))

    items = client.get(f"{BRANDS}/{brand_id}/content", headers=_auth(admin)).json()["items"]
    scores = {item["title"]: item["priority_score"] for item in items}

    assert scores["Evergreen"] == 10
    assert scores["Campaign"] == 30
    assert scores["Fresh"] == 50
    assert scores["Urgent"] > 90  # 50 + high urgency


def test_default_sort_is_priority_descending(client: TestClient) -> None:
    brand_id, admin = _brand(client)
    _create(client, brand_id, admin, title="Evergreen")
    _create(client, brand_id, admin, title="Urgent", content_type="trend", expiry_at=_hours(3))
    _create(client, brand_id, admin, title="Campaign", content_type="campaign")

    items = client.get(f"{BRANDS}/{brand_id}/content", headers=_auth(admin)).json()["items"]

    # SQL ordering must agree with the displayed (Python) scores.
    scores = [item["priority_score"] for item in items]
    assert scores == sorted(scores, reverse=True)
    assert items[0]["title"] == "Urgent"


def test_priority_sort_matches_scores_across_mixed_set(client: TestClient) -> None:
    brand_id, admin = _brand(client)
    for hours in (2, 10, 30, 60, 90):
        _create(
            client, brand_id, admin, title=f"trend-{hours}", content_type="trend",
            expiry_at=_hours(hours),
        )
    _create(client, brand_id, admin, title="camp", content_type="campaign")
    _create(client, brand_id, admin, title="ever")

    items = client.get(
        f"{BRANDS}/{brand_id}/content?limit=100", headers=_auth(admin)
    ).json()["items"]
    scores = [item["priority_score"] for item in items]
    assert scores == sorted(scores, reverse=True)


# ---------------------------------------------------------------- escalation (FR-TREND-4)

def test_escalation_flag_and_endpoint(client: TestClient) -> None:
    brand_id, admin = _brand(client)
    urgent = _create(
        client, brand_id, admin, title="React now", content_type="trend", expiry_at=_hours(5)
    )
    _create(
        client, brand_id, admin, title="Plenty of time", content_type="trend",
        expiry_at=_hours(100),
    )

    detail = client.get(f"/api/v1/content/{urgent['id']}", headers=_auth(admin)).json()
    assert detail["is_escalated"] is True

    escalations = client.get(
        f"{BRANDS}/{brand_id}/content/escalations", headers=_auth(admin)
    ).json()
    assert [item["title"] for item in escalations] == ["React now"]


def test_submitting_urgent_trend_logs_escalation(
    client: TestClient, db_session: Session
) -> None:
    brand_id, admin = _brand(client)
    urgent = _create(
        client, brand_id, admin, title="Wire", content_type="trend", expiry_at=_hours(4)
    )
    client.post(
        f"/api/v1/content/{urgent['id']}/transitions",
        json={"to_status": "in_review"},
        headers=_auth(admin),
    )

    actions = db_session.scalars(select(ActivityLog.action)).all()
    assert "content.escalated" in actions


def test_non_urgent_submission_does_not_log_escalation(
    client: TestClient, db_session: Session
) -> None:
    brand_id, admin = _brand(client)
    calm = _create(
        client, brand_id, admin, title="Calm", content_type="trend", expiry_at=_hours(100)
    )
    client.post(
        f"/api/v1/content/{calm['id']}/transitions",
        json={"to_status": "in_review"},
        headers=_auth(admin),
    )

    actions = db_session.scalars(select(ActivityLog.action)).all()
    assert "content.escalated" not in actions


# ---------------------------------------------------------------- expiry (FR-TREND-5)

def test_expired_trend_excluded_by_default_but_recoverable(
    client: TestClient, db_session: Session
) -> None:
    brand_id, admin = _brand(client)
    live = _create(
        client, brand_id, admin, title="Live", content_type="trend", expiry_at=_hours(48)
    )
    expired = _create(
        client, brand_id, admin, title="Expired", content_type="trend", expiry_at=_hours(1)
    )
    # Force the second one past its window.
    item = db_session.get(ContentItem, uuid.UUID(expired["id"]))
    item.expiry_at = datetime.now(UTC) - timedelta(hours=1)
    db_session.flush()

    default = client.get(f"{BRANDS}/{brand_id}/content", headers=_auth(admin)).json()
    assert [i["title"] for i in default["items"]] == ["Live"]

    with_expired = client.get(
        f"{BRANDS}/{brand_id}/content?include_expired=true", headers=_auth(admin)
    ).json()
    titles = {i["title"] for i in with_expired["items"]}
    assert titles == {"Live", "Expired"}
    expired_item = next(i for i in with_expired["items"] if i["title"] == "Expired")
    assert expired_item["is_expired"] is True

    # live item is unaffected
    assert live["is_expired"] is False
