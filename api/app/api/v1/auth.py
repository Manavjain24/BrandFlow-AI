from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession
from app.core.errors import UnauthorizedError
from app.core.rate_limit import (
    FORGOT_PASSWORD_LIMIT,
    LOGIN_LIMIT,
    RESET_PASSWORD_LIMIT,
    SIGNUP_LIMIT,
    limiter,
)
from app.core.security import create_access_token
from app.core.settings import settings
from app.models import User
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    ResetPasswordRequest,
    SignupRequest,
    UserResponse,
)
from app.services import auth_service
from app.services.email import EmailPort, get_email_provider

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE_PATH = "/api/v1/auth"


def _set_auth_cookies(response: Response, refresh_token: str) -> None:
    max_age = settings.refresh_token_expire_days * 86400
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        max_age=max_age,
        httponly=True,
        secure=settings.is_production,
        samesite="strict",
        path=REFRESH_COOKIE_PATH,
    )
    # UX marker for the Next.js middleware (no secret content). `lax` so
    # top-level navigations from external links still carry it.
    response.set_cookie(
        key=settings.session_marker_cookie_name,
        value="1",
        max_age=max_age,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(settings.refresh_cookie_name, path=REFRESH_COOKIE_PATH)
    response.delete_cookie(settings.session_marker_cookie_name, path="/")


def _session_response(response: Response, db: Session, user: User) -> AuthResponse:
    refresh_token = auth_service.issue_refresh_token(db, user)
    _set_auth_cookies(response, refresh_token)
    return AuthResponse(
        access_token=create_access_token(user.id),
        user=UserResponse.model_validate(user),
    )


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(SIGNUP_LIMIT)
def signup(
    request: Request, response: Response, data: SignupRequest, db: DbSession
) -> AuthResponse:
    user = auth_service.signup(db, data)
    return _session_response(response, db, user)


@router.post("/login", response_model=AuthResponse)
@limiter.limit(LOGIN_LIMIT)
def login(request: Request, response: Response, data: LoginRequest, db: DbSession) -> AuthResponse:
    user = auth_service.authenticate(db, data.email, data.password)
    return _session_response(response, db, user)


@router.post("/refresh", response_model=AuthResponse)
def refresh(request: Request, response: Response, db: DbSession) -> AuthResponse:
    plaintext = request.cookies.get(settings.refresh_cookie_name)
    if not plaintext:
        raise UnauthorizedError("Not authenticated")
    try:
        user, new_token = auth_service.rotate_refresh_token(db, plaintext)
    except UnauthorizedError:
        _clear_auth_cookies(response)
        raise
    _set_auth_cookies(response, new_token)
    return AuthResponse(
        access_token=create_access_token(user.id),
        user=UserResponse.model_validate(user),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(request: Request, response: Response, db: DbSession) -> MessageResponse:
    plaintext = request.cookies.get(settings.refresh_cookie_name)
    if plaintext:
        auth_service.revoke_refresh_token(db, plaintext)
    _clear_auth_cookies(response)
    return MessageResponse(message="Logged out")


@router.post("/forgot-password", response_model=MessageResponse)
@limiter.limit(FORGOT_PASSWORD_LIMIT)
def forgot_password(
    request: Request,
    data: ForgotPasswordRequest,
    db: DbSession,
    mailer: Annotated[EmailPort, Depends(get_email_provider)],
) -> MessageResponse:
    auth_service.create_password_reset(db, data.email, mailer)
    # Identical response whether or not the account exists (FR-AUTH-5).
    return MessageResponse(
        message="If an account exists for this email, a reset link has been sent"
    )


@router.post("/reset-password", response_model=MessageResponse)
@limiter.limit(RESET_PASSWORD_LIMIT)
def reset_password(request: Request, data: ResetPasswordRequest, db: DbSession) -> MessageResponse:
    auth_service.reset_password(db, data.token, data.password)
    return MessageResponse(message="Password updated; please log in")


@router.get("/me", response_model=UserResponse)
def me(user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(user)
