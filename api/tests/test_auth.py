"""API tests for FR-AUTH-1/2/3/5/6 and SEC-1/2/3 (AC-AUTH-1…4)."""

from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import jwt
from fastapi.testclient import TestClient

from app.core.settings import settings

SIGNUP = "/api/v1/auth/signup"
LOGIN = "/api/v1/auth/login"
REFRESH = "/api/v1/auth/refresh"
LOGOUT = "/api/v1/auth/logout"
FORGOT = "/api/v1/auth/forgot-password"
RESET = "/api/v1/auth/reset-password"
ME = "/api/v1/auth/me"

VALID_USER = {"name": "Priya Creator", "email": "priya@example.com", "password": "sunny-day-42"}

COOKIE = settings.refresh_cookie_name
MARKER = settings.session_marker_cookie_name


def _signup(client: TestClient, **overrides: str):
    return client.post(SIGNUP, json={**VALID_USER, **overrides})


def _refresh_with(client: TestClient, token: str):
    """Send a refresh request with an explicit cookie, bypassing the jar."""
    client.cookies.clear()
    return client.post(REFRESH, headers={"Cookie": f"{COOKIE}={token}"})


# ---------------------------------------------------------------- signup

def test_signup_creates_account_and_session(client: TestClient) -> None:
    response = _signup(client)

    assert response.status_code == 201
    body = response.json()
    assert body["user"]["email"] == VALID_USER["email"]
    assert body["access_token"]
    assert "password" not in str(body).lower() or "password_hash" not in body["user"]
    assert response.cookies.get(COOKIE)
    assert response.cookies.get(MARKER) == "1"


def test_signup_duplicate_email_conflicts(client: TestClient) -> None:
    assert _signup(client).status_code == 201
    response = _signup(client)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


def test_signup_rejects_weak_passwords(client: TestClient) -> None:
    too_short = _signup(client, password="ab1")
    no_digit = _signup(client, password="onlyletters")

    assert too_short.status_code == 422
    assert no_digit.status_code == 422
    assert no_digit.json()["error"]["code"] == "validation_error"


def test_signup_normalizes_email_case(client: TestClient) -> None:
    assert _signup(client, email="Priya@Example.COM").status_code == 201
    login = client.post(
        LOGIN, json={"email": "priya@example.com", "password": VALID_USER["password"]}
    )

    assert login.status_code == 200


# ---------------------------------------------------------------- login

def test_login_success_issues_tokens(client: TestClient) -> None:
    _signup(client)
    client.cookies.clear()

    response = client.post(
        LOGIN, json={"email": VALID_USER["email"], "password": VALID_USER["password"]}
    )

    assert response.status_code == 200
    assert response.json()["access_token"]
    assert response.cookies.get(COOKIE)


def test_login_wrong_password_is_generic_401(client: TestClient) -> None:
    _signup(client)

    response = client.post(LOGIN, json={"email": VALID_USER["email"], "password": "wrong-pw-1"})

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Invalid email or password"


def test_login_unknown_email_same_generic_401(client: TestClient) -> None:
    response = client.post(LOGIN, json={"email": "ghost@example.com", "password": "whatever-1"})

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Invalid email or password"


# ---------------------------------------------------------------- protected routes (FR-AUTH-3)

def test_me_requires_authentication(client: TestClient) -> None:
    assert client.get(ME).status_code == 401


def test_me_returns_current_user(client: TestClient) -> None:
    token = _signup(client).json()["access_token"]

    response = client.get(ME, headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["email"] == VALID_USER["email"]


def test_me_rejects_garbage_token(client: TestClient) -> None:
    response = client.get(ME, headers={"Authorization": "Bearer not-a-jwt"})

    assert response.status_code == 401


def test_me_rejects_expired_token(client: TestClient) -> None:
    user_id = _signup(client).json()["user"]["id"]
    now = datetime.now(UTC)
    claims = {
        "sub": user_id,
        "type": "access",
        "iat": now - timedelta(hours=1),
        "exp": now - timedelta(minutes=1),
    }
    expired = jwt.encode(claims, settings.jwt_secret, algorithm="HS256")

    response = client.get(ME, headers={"Authorization": f"Bearer {expired}"})

    assert response.status_code == 401


# ---------------------------------------------------------------- refresh rotation (SEC-2)

def test_refresh_rotates_token(client: TestClient) -> None:
    first = _signup(client).cookies.get(COOKIE)

    response = _refresh_with(client, first)

    assert response.status_code == 200
    assert response.json()["access_token"]
    second = response.cookies.get(COOKIE)
    assert second and second != first


def test_refresh_reuse_revokes_family(client: TestClient) -> None:
    first = _signup(client).cookies.get(COOKIE)
    second = _refresh_with(client, first).cookies.get(COOKIE)

    reuse = _refresh_with(client, first)
    assert reuse.status_code == 401

    # The whole family is dead, including the newest token.
    after = _refresh_with(client, second)
    assert after.status_code == 401


def test_refresh_without_cookie_401(client: TestClient) -> None:
    client.cookies.clear()
    assert client.post(REFRESH).status_code == 401


# ---------------------------------------------------------------- logout (FR-AUTH-6)

def test_logout_revokes_refresh_token(client: TestClient) -> None:
    token = _signup(client).cookies.get(COOKIE)

    logout = client.post(LOGOUT)
    assert logout.status_code == 200

    assert _refresh_with(client, token).status_code == 401


# ------------------------------------------------------- forgot / reset (FR-AUTH-5)

def test_forgot_password_same_response_either_way(client: TestClient, mailer) -> None:
    _signup(client)

    known = client.post(FORGOT, json={"email": VALID_USER["email"]})
    unknown = client.post(FORGOT, json={"email": "ghost@example.com"})

    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()
    assert len(mailer.sent) == 1  # only the real account got an email


def _extract_reset_token(mailer) -> str:
    _, link = mailer.sent[-1]
    return parse_qs(urlparse(link).query)["token"][0]


def test_full_password_reset_flow(client: TestClient, mailer) -> None:
    old_refresh = _signup(client).cookies.get(COOKIE)
    client.post(FORGOT, json={"email": VALID_USER["email"]})
    token = _extract_reset_token(mailer)

    reset = client.post(RESET, json={"token": token, "password": "brand-new-pw-9"})
    assert reset.status_code == 200

    # Old password dead, new one works.
    old_login = client.post(
        LOGIN, json={"email": VALID_USER["email"], "password": VALID_USER["password"]}
    )
    assert old_login.status_code == 401
    new_login = client.post(
        LOGIN, json={"email": VALID_USER["email"], "password": "brand-new-pw-9"}
    )
    assert new_login.status_code == 200

    # Pre-reset sessions are revoked (AC-AUTH-4).
    assert _refresh_with(client, old_refresh).status_code == 401


def test_reset_token_is_single_use(client: TestClient, mailer) -> None:
    _signup(client)
    client.post(FORGOT, json={"email": VALID_USER["email"]})
    token = _extract_reset_token(mailer)

    first = client.post(RESET, json={"token": token, "password": "first-use-pw-1"})
    assert first.status_code == 200
    second = client.post(RESET, json={"token": token, "password": "second-use-pw-2"})

    assert second.status_code == 401


def test_reset_rejects_unknown_token(client: TestClient) -> None:
    response = client.post(RESET, json={"token": "x" * 32, "password": "whatever-pw-1"})

    assert response.status_code == 401


# ---------------------------------------------------------------- rate limiting (SEC-3)

def test_login_rate_limited_after_10_per_minute(client: TestClient) -> None:
    from app.core.rate_limit import limiter

    limiter.reset()
    limiter.enabled = True
    try:
        payload = {"email": "ghost@example.com", "password": "wrong-pw-1"}
        for _ in range(10):
            assert client.post(LOGIN, json=payload).status_code == 401

        blocked = client.post(LOGIN, json=payload)
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "rate_limited"
    finally:
        limiter.enabled = False
        limiter.reset()
