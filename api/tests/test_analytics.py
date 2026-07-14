"""API tests for analytics and the activity log (FR-ANLT-1/2, FR-LOG-2, AC §8)."""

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


def _publish(client: TestClient, brand_id: str, creator: dict, manager: dict, **overrides) -> dict:
    item = _create(client, brand_id, creator, **overrides)
    _move(client, item["id"], creator, "in_review")
    _move(client, item["id"], manager, "approved")
    _move(client, item["id"], manager, "published")
    return item


def _analytics(client: TestClient, brand_id: str, user: dict, period: int = 30) -> dict:
    response = client.get(
        f"{BRANDS}/{brand_id}/analytics?period={period}", headers=_auth(user)
    )
    assert response.status_code == 200, response.text
    return response.json()


# ---------------------------------------------------------------- analytics

def test_analytics_period_validation(client: TestClient) -> None:
    brand_id, _, manager, _ = _team(client)
    assert client.get(
        f"{BRANDS}/{brand_id}/analytics?period=45", headers=_auth(manager)
    ).status_code == 400
    for period in (7, 30, 90):
        assert _analytics(client, brand_id, manager, period)["period_days"] == period


def test_approval_and_publishing_metrics(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    _publish(client, brand_id, creator, manager, title="Shipped one")
    _publish(client, brand_id, creator, manager, title="Shipped two")

    data = _analytics(client, brand_id, manager)
    assert data["approvals_count"] == 2
    assert data["avg_approval_time_hours"] is not None
    assert data["published_count"] == 2
    assert data["publishing_speed_hours"] is not None


def test_bottlenecks_attribute_to_approver(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    item = _create(client, brand_id, creator)
    _move(client, item["id"], creator, "in_review")
    _move(client, item["id"], manager, "approved")

    data = _analytics(client, brand_id, manager)
    assert len(data["bottlenecks"]) == 1
    assert data["bottlenecks"][0]["approver_name"] == "Manager"
    assert data["bottlenecks"][0]["decisions"] == 1


def test_longest_waiting_lists_in_review(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    item = _create(client, brand_id, creator, title="Still waiting")
    _move(client, item["id"], creator, "in_review")

    data = _analytics(client, brand_id, manager)
    titles = [w["title"] for w in data["longest_waiting"]]
    assert "Still waiting" in titles
    assert all(w["waiting_hours"] >= 0 for w in data["longest_waiting"])


def test_revision_distribution(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    # One item with a revision round, one clean.
    revised = _create(client, brand_id, creator, title="Revised")
    _move(client, revised["id"], creator, "in_review")
    _move(client, revised["id"], manager, "revision_requested", note="Redo")
    clean = _create(client, brand_id, creator, title="Clean")
    _move(client, clean["id"], creator, "in_review")

    data = _analytics(client, brand_id, manager)
    assert data["revision_sample"] == 2
    dist = {b["label"]: b["items"] for b in data["revision_distribution"]}
    assert dist["0"] == 1
    assert dist["1"] == 1


def test_trend_on_time_rate(client: TestClient) -> None:
    from datetime import UTC, datetime, timedelta

    brand_id, _, manager, creator = _team(client)
    future = (datetime.now(UTC) + timedelta(days=2)).isoformat()
    _publish(client, brand_id, creator, manager, title="Trend on time",
             content_type="trend", expiry_at=future)

    data = _analytics(client, brand_id, manager)
    assert data["trend_published"] == 1
    assert data["trend_on_time"] == 1
    assert data["trend_on_time_rate"] == 1.0


def test_empty_analytics(client: TestClient) -> None:
    brand_id, _, manager, _ = _team(client)
    data = _analytics(client, brand_id, manager)
    assert data["approvals_count"] == 0
    assert data["avg_approval_time_hours"] is None
    assert data["bottlenecks"] == []
    assert data["trend_on_time_rate"] is None


def test_analytics_brand_isolated(client: TestClient) -> None:
    brand_id, _, manager, creator = _team(client)
    _publish(client, brand_id, creator, manager)

    owner_b = _signup(client, "ownerb@example.com")
    brand_b = client.post(
        BRANDS, json={**BRAND_CORE, "name": "Other"}, headers=_auth(owner_b)
    ).json()
    data = _analytics(client, brand_b["id"], owner_b)
    assert data["approvals_count"] == 0


# ---------------------------------------------------------------- activity log

def test_activity_log_records_and_filters(client: TestClient) -> None:
    brand_id, admin, manager, creator = _team(client)
    item = _create(client, brand_id, creator, title="Logged")
    _move(client, item["id"], creator, "in_review")
    _move(client, item["id"], manager, "approved")

    log = client.get(f"{BRANDS}/{brand_id}/activity", headers=_auth(manager)).json()
    actions = [row["action"] for row in log["items"]]
    assert "content.created" in actions
    assert "content.transitioned" in actions
    # Newest first.
    ids = [row["id"] for row in log["items"]]
    assert ids == sorted(ids, reverse=True)

    # Filter by action.
    transitions = client.get(
        f"{BRANDS}/{brand_id}/activity?action=content.transitioned", headers=_auth(manager)
    ).json()
    assert all(row["action"] == "content.transitioned" for row in transitions["items"])

    # Filter by actor.
    by_creator = client.get(
        f"{BRANDS}/{brand_id}/activity?actor_id={creator['id']}", headers=_auth(manager)
    ).json()
    assert all(row["actor_id"] == creator["id"] for row in by_creator["items"])


def test_activity_log_pagination(client: TestClient) -> None:
    brand_id, admin, manager, creator = _team(client)
    for index in range(5):
        _create(client, brand_id, creator, title=f"Item {index}")

    first = client.get(f"{BRANDS}/{brand_id}/activity?limit=3", headers=_auth(manager)).json()
    assert len(first["items"]) == 3
    assert first["next_cursor"] is not None

    second = client.get(
        f"{BRANDS}/{brand_id}/activity?limit=3&cursor={first['next_cursor']}",
        headers=_auth(manager),
    ).json()
    first_ids = {row["id"] for row in first["items"]}
    second_ids = {row["id"] for row in second["items"]}
    assert first_ids.isdisjoint(second_ids)


def test_activity_log_forbidden_for_creators(client: TestClient) -> None:
    brand_id, _, _, creator = _team(client)
    response = client.get(f"{BRANDS}/{brand_id}/activity", headers=_auth(creator))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_activity_log_requires_membership(client: TestClient) -> None:
    brand_id, _, _, _ = _team(client)
    outsider = _signup(client, "outsider@example.com")
    assert client.get(
        f"{BRANDS}/{brand_id}/activity", headers=_auth(outsider)
    ).status_code == 404
