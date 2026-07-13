"""API tests for FR-CONT-1…7 (AC-CONT-1…4) including state rules and media."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import ContentItem
from app.models.enums import ContentStatus


def _force_status(db: Session, content_id: str, status: ContentStatus) -> None:
    item = db.get(ContentItem, uuid.UUID(content_id))
    item.status = status.value
    db.flush()

BRANDS = "/api/v1/brands"

BRAND_CORE = {
    "name": "Lumen Coffee",
    "industry": "Food & Beverage",
    "target_audience": "Urban professionals",
    "tone_of_voice": "Warm",
}


def _signup(client: TestClient, email: str, name: str = "Someone") -> dict:
    response = client.post(
        "/api/v1/auth/signup",
        json={"name": name, "email": email, "password": "test-pass-42"},
    )
    assert response.status_code == 201, response.text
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
    payload = {"title": "First post", "body": "Hello", "content_type": "evergreen", **overrides}
    response = client.post(f"{BRANDS}/{brand_id}/content", json=payload, headers=_auth(user))
    assert response.status_code == 201, response.text
    return response.json()


def _future() -> str:
    return (datetime.now(UTC) + timedelta(days=2)).isoformat()


# ---------------------------------------------------------------- create (AC-CONT-1)

def test_create_starts_in_draft(client: TestClient) -> None:
    brand_id, _, _, creator = _team(client)
    content = _create(client, brand_id, creator)

    assert content["status"] == "draft"
    assert content["author_name"] == "Creator"
    assert content["can_edit"] is True
    assert content["can_delete"] is True


def test_trend_requires_future_expiry(client: TestClient) -> None:
    brand_id, _, _, creator = _team(client)
    missing = client.post(
        f"{BRANDS}/{brand_id}/content",
        json={"title": "T", "content_type": "trend"},
        headers=_auth(creator),
    )
    past = client.post(
        f"{BRANDS}/{brand_id}/content",
        json={"title": "T", "content_type": "trend", "expiry_at": "2020-01-01T00:00:00Z"},
        headers=_auth(creator),
    )

    assert missing.status_code == 422
    assert past.status_code == 422
    assert _create(client, brand_id, creator, content_type="trend", expiry_at=_future())


def test_non_member_cannot_create_or_list(client: TestClient) -> None:
    brand_id, _, _, _ = _team(client)
    outsider = _signup(client, "outsider@example.com")

    create = client.post(
        f"{BRANDS}/{brand_id}/content",
        json={"title": "X", "content_type": "evergreen"},
        headers=_auth(outsider),
    )
    listing = client.get(f"{BRANDS}/{brand_id}/content", headers=_auth(outsider))

    assert create.status_code == 404
    assert listing.status_code == 404


# ---------------------------------------------------------------- edit rules (AC-CONT-1)

def test_author_and_manager_can_edit_other_creator_cannot(client: TestClient) -> None:
    brand_id, admin, manager, creator = _team(client)
    other_creator = _signup(client, "creator2@example.com", "Creator2")
    client.post(
        f"{BRANDS}/{brand_id}/members",
        json={"email": other_creator["email"], "role": "creator"},
        headers=_auth(admin),
    )
    content = _create(client, brand_id, creator)
    url = f"/api/v1/content/{content['id']}"

    by_author = client.patch(url, json={"title": "By author"}, headers=_auth(creator))
    by_manager = client.patch(url, json={"title": "By manager"}, headers=_auth(manager))
    denied = client.patch(url, json={"title": "Nope"}, headers=_auth(other_creator))

    assert by_author.status_code == 200
    assert by_manager.status_code == 200
    assert denied.status_code == 403


def test_edit_blocked_outside_editable_states(
    client: TestClient, db_session: Session
) -> None:
    brand_id, _, _, creator = _team(client)
    content = _create(client, brand_id, creator)

    _force_status(db_session, content["id"], ContentStatus.IN_REVIEW)

    response = client.patch(
        f"/api/v1/content/{content['id']}", json={"title": "New"}, headers=_auth(creator)
    )
    assert response.status_code == 409


def test_type_change_to_trend_requires_expiry(client: TestClient) -> None:
    brand_id, _, _, creator = _team(client)
    content = _create(client, brand_id, creator)

    response = client.patch(
        f"/api/v1/content/{content['id']}",
        json={"content_type": "trend"},
        headers=_auth(creator),
    )
    assert response.status_code == 400

    ok = client.patch(
        f"/api/v1/content/{content['id']}",
        json={"content_type": "trend", "expiry_at": _future()},
        headers=_auth(creator),
    )
    assert ok.status_code == 200


# ---------------------------------------------------------------- delete (AC-CONT-2)

def test_delete_rules(client: TestClient, db_session: Session) -> None:
    brand_id, admin, _, creator = _team(client)
    other = _signup(client, "creator2@example.com", "Creator2")
    client.post(
        f"{BRANDS}/{brand_id}/members",
        json={"email": other["email"], "role": "creator"},
        headers=_auth(admin),
    )

    mine = _create(client, brand_id, creator)
    assert client.delete(f"/api/v1/content/{mine['id']}", headers=_auth(creator)).status_code == 204
    # Soft-deleted: detail 404s, list excludes.
    assert client.get(f"/api/v1/content/{mine['id']}", headers=_auth(creator)).status_code == 404

    theirs = _create(client, brand_id, other)
    denied = client.delete(f"/api/v1/content/{theirs['id']}", headers=_auth(creator))
    assert denied.status_code == 403

    # Admin can delete non-published, but not published.
    in_review = _create(client, brand_id, creator, title="In review")
    _force_status(db_session, in_review["id"], ContentStatus.IN_REVIEW)
    assert (
        client.delete(f"/api/v1/content/{in_review['id']}", headers=_auth(admin)).status_code
        == 204
    )

    published = _create(client, brand_id, creator, title="Published")
    _force_status(db_session, published["id"], ContentStatus.PUBLISHED)
    assert (
        client.delete(f"/api/v1/content/{published['id']}", headers=_auth(admin)).status_code
        == 403
    )


# ---------------------------------------------------------------- assignment (AC-CONT-4)

def test_assignees_and_my_work_filter(client: TestClient) -> None:
    brand_id, admin, manager, creator = _team(client)
    content = _create(client, brand_id, creator)

    response = client.put(
        f"/api/v1/content/{content['id']}/assignees",
        json={"user_ids": [creator["id"], manager["id"]]},
        headers=_auth(manager),
    )
    assert response.status_code == 200
    assert {a["name"] for a in response.json()["assignees"]} == {"Creator", "Manager"}

    mine = client.get(
        f"{BRANDS}/{brand_id}/content?assigned_to_me=true", headers=_auth(manager)
    ).json()
    assert [item["id"] for item in mine["items"]] == [content["id"]]

    outsider = _signup(client, "outsider@example.com")
    bad = client.put(
        f"/api/v1/content/{content['id']}/assignees",
        json={"user_ids": [outsider["id"]]},
        headers=_auth(manager),
    )
    assert bad.status_code == 409


# ---------------------------------------------------------------- listing (AC-CONT-4)

def test_list_filters_sort_and_pagination(client: TestClient) -> None:
    brand_id, admin, _, creator = _team(client)
    for index in range(3):
        _create(client, brand_id, creator, title=f"Evergreen {index}")
    _create(client, brand_id, creator, title="Hot", content_type="trend", expiry_at=_future())

    everything = client.get(f"{BRANDS}/{brand_id}/content", headers=_auth(creator)).json()
    assert everything["total"] == 4

    trends = client.get(
        f"{BRANDS}/{brand_id}/content?type=trend", headers=_auth(creator)
    ).json()
    assert [item["title"] for item in trends["items"]] == ["Hot"]

    page = client.get(
        f"{BRANDS}/{brand_id}/content?limit=2&offset=2", headers=_auth(creator)
    ).json()
    assert page["total"] == 4
    assert len(page["items"]) == 2

    by_expiry = client.get(
        f"{BRANDS}/{brand_id}/content?sort=expiry", headers=_auth(creator)
    ).json()
    assert by_expiry["items"][0]["title"] == "Hot"  # dated items first


def test_list_is_brand_isolated(client: TestClient) -> None:
    brand_id, admin, _, creator = _team(client)
    _create(client, brand_id, creator, title="Brand A post")

    other_owner = _signup(client, "otherowner@example.com")
    other_brand = client.post(
        BRANDS, json={**BRAND_CORE, "name": "Other"}, headers=_auth(other_owner)
    ).json()

    listing = client.get(
        f"{BRANDS}/{other_brand['id']}/content", headers=_auth(other_owner)
    ).json()
    assert listing["total"] == 0

    # And the item id is unreachable cross-tenant.
    item = client.get(f"{BRANDS}/{brand_id}/content", headers=_auth(creator)).json()["items"][0]
    assert (
        client.get(f"/api/v1/content/{item['id']}", headers=_auth(other_owner)).status_code
        == 404
    )


# ---------------------------------------------------------------- media (AC-CONT-3)

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def _upload(client: TestClient, content_id: str, user: dict, *, name="pic.png",
            mime="image/png", data: bytes = PNG_BYTES):
    return client.post(
        f"/api/v1/content/{content_id}/attachments",
        files={"file": (name, data, mime)},
        headers=_auth(user),
    )


def test_attachment_upload_and_signed_serving(client: TestClient) -> None:
    brand_id, _, _, creator = _team(client)
    content = _create(client, brand_id, creator)

    uploaded = _upload(client, content["id"], creator)
    assert uploaded.status_code == 201, uploaded.text
    attachment = uploaded.json()
    assert attachment["url"].startswith("/api/v1/media/")

    served = client.get(attachment["url"])
    assert served.status_code == 200
    assert served.content == PNG_BYTES

    # Tampered signature is rejected.
    tampered = attachment["url"].rsplit("sig=", 1)[0] + "sig=" + "0" * 64
    assert client.get(tampered).status_code == 401


def test_attachment_type_and_size_limits(client: TestClient) -> None:
    brand_id, _, _, creator = _team(client)
    content = _create(client, brand_id, creator)

    wrong_type = _upload(client, content["id"], creator, name="doc.pdf", mime="application/pdf")
    assert wrong_type.status_code == 415

    too_big = _upload(client, content["id"], creator, data=b"0" * (10 * 1024 * 1024 + 1))
    assert too_big.status_code == 413


def test_attachment_delete(client: TestClient, fake_storage) -> None:
    brand_id, _, _, creator = _team(client)
    content = _create(client, brand_id, creator)
    attachment = _upload(client, content["id"], creator).json()
    assert len(fake_storage.files) == 1

    response = client.delete(
        f"/api/v1/content/{content['id']}/attachments/{attachment['id']}",
        headers=_auth(creator),
    )
    assert response.status_code == 204
    assert fake_storage.files == {}
