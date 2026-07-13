"""API tests for FR-BRAND-1…6 (AC-BRAND-1…4) including cross-tenant isolation."""

from fastapi.testclient import TestClient

BRANDS = "/api/v1/brands"

BRAND_CORE = {
    "name": "Lumen Coffee",
    "industry": "Food & Beverage",
    "target_audience": "Urban professionals",
    "tone_of_voice": "Warm, considered",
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


def _create_brand(client: TestClient, user: dict, **overrides) -> dict:
    response = client.post(BRANDS, json={**BRAND_CORE, **overrides}, headers=_auth(user))
    assert response.status_code == 201, response.text
    return response.json()


# ---------------------------------------------------------------- creation (AC-BRAND-1)

def test_create_brand_makes_creator_admin(client: TestClient) -> None:
    owner = _signup(client, "owner@example.com")
    brand = _create_brand(client, owner)

    assert brand["my_role"] == "admin"
    assert brand["completed_fields"] == 4  # required core only
    assert brand["total_fields"] == 15

    summaries = client.get(BRANDS, headers=_auth(owner)).json()
    assert [s["my_role"] for s in summaries] == ["admin"]


def test_create_brand_requires_core_fields(client: TestClient) -> None:
    owner = _signup(client, "owner@example.com")
    response = client.post(
        BRANDS, json={"name": "No core"}, headers=_auth(owner)
    )

    assert response.status_code == 422


def test_extended_fields_optional_and_counted(client: TestClient) -> None:
    owner = _signup(client, "owner@example.com")
    brand = _create_brand(
        client, owner, mission="Great coffee", forbidden_words=["cheap", "bargain"]
    )

    assert brand["completed_fields"] == 6
    assert brand["forbidden_words"] == ["cheap", "bargain"]


def test_forbidden_words_reject_case_insensitive_duplicates(client: TestClient) -> None:
    owner = _signup(client, "owner@example.com")
    response = client.post(
        BRANDS,
        json={**BRAND_CORE, "forbidden_words": ["Cheap", "cheap"]},
        headers=_auth(owner),
    )

    assert response.status_code == 422


# ---------------------------------------------------------------- isolation (SEC-5)

def test_non_member_gets_404_not_403(client: TestClient) -> None:
    owner = _signup(client, "owner@example.com")
    outsider = _signup(client, "outsider@example.com")
    brand = _create_brand(client, owner)

    for method, url in [
        ("get", f"{BRANDS}/{brand['id']}"),
        ("patch", f"{BRANDS}/{brand['id']}"),
        ("get", f"{BRANDS}/{brand['id']}/members"),
        ("post", f"{BRANDS}/{brand['id']}/members"),
    ]:
        response = getattr(client, method)(
            url,
            headers=_auth(outsider),
            **({"json": {}} if method in ("patch", "post") else {}),
        )
        assert response.status_code in (404, 422), f"{method} {url}: {response.status_code}"
        if response.status_code == 404:
            assert response.json()["error"]["code"] == "not_found"


def test_brand_list_only_shows_own_brands(client: TestClient) -> None:
    owner_a = _signup(client, "a@example.com")
    owner_b = _signup(client, "b@example.com")
    _create_brand(client, owner_a, name="Brand A")
    _create_brand(client, owner_b, name="Brand B")

    names_a = [b["name"] for b in client.get(BRANDS, headers=_auth(owner_a)).json()]
    assert names_a == ["Brand A"]


# ---------------------------------------------------------------- roles on update

def _brand_with_team(client: TestClient) -> tuple[dict, dict, dict, dict]:
    admin = _signup(client, "admin@example.com", "Admin")
    manager = _signup(client, "manager@example.com", "Manager")
    creator = _signup(client, "creator@example.com", "Creator")
    brand = _create_brand(client, admin)
    for user, role in [(manager, "manager"), (creator, "creator")]:
        response = client.post(
            f"{BRANDS}/{brand['id']}/members",
            json={"email": user["email"], "role": role},
            headers=_auth(admin),
        )
        assert response.status_code == 201, response.text
    return brand, admin, manager, creator


def test_update_brand_role_matrix(client: TestClient) -> None:
    brand, admin, manager, creator = _brand_with_team(client)
    url = f"{BRANDS}/{brand['id']}"

    assert client.patch(url, json={"mission": "M"}, headers=_auth(manager)).status_code == 200
    denied = client.patch(url, json={"mission": "M"}, headers=_auth(creator))
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "forbidden"


def test_member_management_is_admin_only(client: TestClient) -> None:
    brand, admin, manager, creator = _brand_with_team(client)

    response = client.post(
        f"{BRANDS}/{brand['id']}/members",
        json={"email": "new@example.com", "role": "creator"},
        headers=_auth(manager),
    )
    assert response.status_code == 403

    response = client.patch(
        f"{BRANDS}/{brand['id']}/members/{creator['id']}",
        json={"role": "manager"},
        headers=_auth(manager),
    )
    assert response.status_code == 403


# ---------------------------------------------------------------- invitations (AC-BRAND-3)

def test_invite_existing_user_attaches_immediately(client: TestClient) -> None:
    admin = _signup(client, "admin@example.com")
    invitee = _signup(client, "invitee@example.com", "Invitee")
    brand = _create_brand(client, admin)

    response = client.post(
        f"{BRANDS}/{brand['id']}/members",
        json={"email": "invitee@example.com", "role": "manager"},
        headers=_auth(admin),
    )
    assert response.status_code == 201
    assert response.json()["attached_existing_user"] is True

    brands_of_invitee = client.get(BRANDS, headers=_auth(invitee)).json()
    assert [b["my_role"] for b in brands_of_invitee] == ["manager"]


def test_invite_unknown_email_then_signup_attaches(client: TestClient) -> None:
    admin = _signup(client, "admin@example.com")
    brand = _create_brand(client, admin)

    response = client.post(
        f"{BRANDS}/{brand['id']}/members",
        json={"email": "future@example.com", "role": "creator"},
        headers=_auth(admin),
    )
    assert response.status_code == 201
    assert response.json()["attached_existing_user"] is False

    pending = client.get(f"{BRANDS}/{brand['id']}/invitations", headers=_auth(admin)).json()
    assert [i["email"] for i in pending] == ["future@example.com"]

    # Signing up with the invited email lands in the brand with the role.
    future = _signup(client, "future@example.com", "Future")
    brands_of_future = client.get(BRANDS, headers=_auth(future)).json()
    assert [b["my_role"] for b in brands_of_future] == ["creator"]

    pending_after = client.get(
        f"{BRANDS}/{brand['id']}/invitations", headers=_auth(admin)
    ).json()
    assert pending_after == []


def test_duplicate_pending_invite_conflicts(client: TestClient) -> None:
    admin = _signup(client, "admin@example.com")
    brand = _create_brand(client, admin)
    url = f"{BRANDS}/{brand['id']}/members"
    payload = {"email": "future@example.com", "role": "creator"}

    assert client.post(url, json=payload, headers=_auth(admin)).status_code == 201
    assert client.post(url, json=payload, headers=_auth(admin)).status_code == 409


def test_inviting_existing_member_conflicts(client: TestClient) -> None:
    brand, admin, manager, _ = _brand_with_team(client)
    response = client.post(
        f"{BRANDS}/{brand['id']}/members",
        json={"email": manager["email"], "role": "creator"},
        headers=_auth(admin),
    )
    assert response.status_code == 409


def test_revoked_invitation_can_be_reissued(client: TestClient) -> None:
    admin = _signup(client, "admin@example.com")
    brand = _create_brand(client, admin)
    url = f"{BRANDS}/{brand['id']}/members"
    payload = {"email": "future@example.com", "role": "creator"}

    created = client.post(url, json=payload, headers=_auth(admin)).json()
    invitation_id = created["invitation"]["id"]
    revoke = client.delete(
        f"{BRANDS}/{brand['id']}/invitations/{invitation_id}", headers=_auth(admin)
    )
    assert revoke.status_code == 204

    assert client.post(url, json=payload, headers=_auth(admin)).status_code == 201


# ---------------------------------------------------------------- role changes & removal

def test_change_role_and_remove_member(client: TestClient) -> None:
    brand, admin, manager, creator = _brand_with_team(client)

    promoted = client.patch(
        f"{BRANDS}/{brand['id']}/members/{creator['id']}",
        json={"role": "manager"},
        headers=_auth(admin),
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "manager"

    removed = client.delete(
        f"{BRANDS}/{brand['id']}/members/{manager['id']}", headers=_auth(admin)
    )
    assert removed.status_code == 204

    # Removed member loses access entirely (404, not 403).
    assert client.get(f"{BRANDS}/{brand['id']}", headers=_auth(manager)).status_code == 404


def test_last_admin_cannot_be_demoted_or_removed(client: TestClient) -> None:
    brand, admin, _, _ = _brand_with_team(client)

    demote = client.patch(
        f"{BRANDS}/{brand['id']}/members/{admin['id']}",
        json={"role": "creator"},
        headers=_auth(admin),
    )
    assert demote.status_code == 409

    remove = client.delete(
        f"{BRANDS}/{brand['id']}/members/{admin['id']}", headers=_auth(admin)
    )
    assert remove.status_code == 409
