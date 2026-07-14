"""API tests for the role-aware dashboard (FR-DASH-1/2/3, AC §7)."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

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
        "title": "Post",
        "body": "A perfectly reasonable body for review purposes today.",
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


def _dash(client: TestClient, brand_id: str, user: dict) -> dict:
    response = client.get(f"{BRANDS}/{brand_id}/dashboard", headers=_auth(user))
    assert response.status_code == 200, response.text
    return response.json()


def _future() -> str:
    return (datetime.now(UTC) + timedelta(days=2)).isoformat()


# ---------------------------------------------------------------- pending queue

def test_pending_queue_priority_sorted(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    evergreen = _create(client, brand_id, creator, title="Evergreen")
    trend = _create(client, brand_id, creator, title="Trend", content_type="trend",
                    expiry_at=_future())
    _move(client, evergreen["id"], creator, "in_review")
    _move(client, trend["id"], creator, "in_review")

    dash = _dash(client, brand_id, manager)
    assert dash["pending_count"] == 2
    titles = [c["title"] for c in dash["pending_approvals"]]
    assert titles[0] == "Trend"  # higher priority than evergreen


def test_role_is_reported(client: TestClient) -> None:
    brand_id, admin, manager, creator = _team(client)
    assert _dash(client, brand_id, manager)["my_role"] == "manager"
    assert _dash(client, brand_id, creator)["my_role"] == "creator"
    assert _dash(client, brand_id, admin)["my_role"] == "admin"


# ---------------------------------------------------------------- my work (creator)

def test_my_work_shows_assigned_unfinished(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    assigned = _create(client, brand_id, creator, title="Assigned")
    _create(client, brand_id, creator, title="Unassigned")
    client.put(
        f"/api/v1/content/{assigned['id']}/assignees",
        json={"user_ids": [creator["id"]]},
        headers=_auth(manager),
    )

    dash = _dash(client, brand_id, creator)
    assert [c["title"] for c in dash["my_work"]] == ["Assigned"]


# ---------------------------------------------------------------- revision requests

def test_revision_requests_surface(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    item = _create(client, brand_id, creator, title="Needs work")
    _move(client, item["id"], creator, "in_review")
    _move(client, item["id"], manager, "revision_requested", note="Fix the hook")

    dash = _dash(client, brand_id, manager)
    assert [c["title"] for c in dash["revision_requests"]] == ["Needs work"]


# ---------------------------------------------------------------- trends & escalations

def test_active_trends_and_escalations(client: TestClient, db_session) -> None:
    import uuid

    from app.models import ContentItem

    brand_id, _, manager, creator = _team(client)
    urgent = _create(client, brand_id, creator, title="Urgent trend",
                     content_type="trend", expiry_at=_future())
    _move(client, urgent["id"], creator, "in_review")
    # Pull expiry inside the 24h escalation window.
    item = db_session.get(ContentItem, uuid.UUID(urgent["id"]))
    item.expiry_at = datetime.now(UTC) + timedelta(hours=6)
    db_session.flush()

    dash = _dash(client, brand_id, manager)
    assert any(c["title"] == "Urgent trend" for c in dash["active_trends"])
    assert [c["title"] for c in dash["escalations"]] == ["Urgent trend"]


# ---------------------------------------------------------------- published & approval time

def test_recent_published_and_avg_approval_time(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    item = _create(client, brand_id, creator, title="Shipped")
    _move(client, item["id"], creator, "in_review")
    _move(client, item["id"], manager, "approved")
    _move(client, item["id"], manager, "published")

    dash = _dash(client, brand_id, manager)
    assert [c["title"] for c in dash["recent_published"]] == ["Shipped"]
    # Submit and approve happened moments apart → a small non-negative average.
    assert dash["avg_approval_time_hours"] is not None
    assert dash["avg_approval_time_hours"] >= 0


# ---------------------------------------------------------------- AI KPIs (FR-DASH-2)

def test_ai_scores_empty_until_reviews(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    dash = _dash(client, brand_id, manager)
    assert dash["reviewed_count"] == 0
    assert dash["brand_score"] is None
    assert dash["originality_score"] is None


def test_ai_scores_populate_after_submit(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    item = _create(client, brand_id, creator)
    _move(client, item["id"], creator, "in_review")  # triggers AI review

    dash = _dash(client, brand_id, manager)
    assert dash["reviewed_count"] == 1
    assert 0 <= dash["brand_score"] <= 100
    assert 0 <= dash["originality_score"] <= 100


# ---------------------------------------------------------------- isolation

def test_dashboard_requires_membership(client: TestClient) -> None:
    brand_id, _, _, _ = _team(client)
    outsider = _signup(client, "outsider@example.com")
    assert client.get(
        f"{BRANDS}/{brand_id}/dashboard", headers=_auth(outsider)
    ).status_code == 404


def test_dashboard_is_brand_scoped(client: TestClient) -> None:
    brand_id_a, _, manager_a, creator_a = _team(client)
    _move(client, _create(client, brand_id_a, creator_a, title="A post")["id"],
          creator_a, "in_review")

    owner_b = _signup(client, "ownerb@example.com")
    brand_b = client.post(
        BRANDS, json={**BRAND_CORE, "name": "Other"}, headers=_auth(owner_b)
    ).json()

    dash_b = _dash(client, brand_b["id"], owner_b)
    assert dash_b["pending_count"] == 0
    assert dash_b["pending_approvals"] == []
