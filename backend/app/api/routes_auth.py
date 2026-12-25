"""Optional accounts: email/password register/login, Google sign-in, logout, current user."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.api.deps import AppContainer, SessionContext, get_container, get_session
from app.models.auth import (
    AccountDataSummary,
    AuthResponse,
    DeleteDataResponse,
    GoogleAuthRequest,
    LoginRequest,
    RegisterRequest,
    UserProfile,
)
from app.services.auth import AuthError
from app.services.rate_limit import RateLimitExceeded, SlidingWindowRateLimiter

router = APIRouter(prefix="/auth", tags=["auth"])
_auth_limiter = SlidingWindowRateLimiter(requests_per_minute=20)


def _check_auth_rate_limit(key: str) -> None:
    try:
        _auth_limiter.check(key)
    except RateLimitExceeded as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Please wait a minute and try again.",
        ) from exc


def _set_auth_cookie(response: Response, token: str, container: AppContainer) -> None:
    response.set_cookie(
        key=container.settings.session_cookie_name,
        value=token,
        httponly=True,
        secure=container.settings.session_cookie_secure,
        samesite=container.settings.session_cookie_samesite,  # type: ignore[arg-type]
        max_age=86400 * 7,
        path="/",
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest,
    response: Response,
    container: AppContainer = Depends(get_container),
) -> AuthResponse:
    if not container.settings.auth_enabled:
        raise HTTPException(status_code=403, detail="User accounts are disabled on this deployment.")
    _check_auth_rate_limit(f"register:{body.email.strip().lower()}")
    try:
        user, token = container.auth.register_local(body.email, body.password, body.name)
    except AuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _set_auth_cookie(response, token, container)
    return AuthResponse(user=user, token=token, message="Account created.")


@router.post("/login", response_model=AuthResponse)
def login(
    body: LoginRequest,
    response: Response,
    container: AppContainer = Depends(get_container),
) -> AuthResponse:
    if not container.settings.auth_enabled:
        raise HTTPException(status_code=403, detail="User accounts are disabled on this deployment.")
    _check_auth_rate_limit(f"login:{body.email.strip().lower()}")
    try:
        user, token = container.auth.login_local(body.email, body.password)
    except AuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    _set_auth_cookie(response, token, container)
    return AuthResponse(user=user, token=token, message="Signed in.")


@router.post("/google", response_model=AuthResponse)
def login_google(
    body: GoogleAuthRequest,
    response: Response,
    container: AppContainer = Depends(get_container),
) -> AuthResponse:
    if not container.settings.auth_enabled:
        raise HTTPException(status_code=403, detail="User accounts are disabled on this deployment.")
    try:
        user, token = container.auth.login_google(body.credential)
    except AuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _set_auth_cookie(response, token, container)
    return AuthResponse(user=user, token=token, message="Signed in with Google.")


@router.post("/logout")
def logout(response: Response, container: AppContainer = Depends(get_container)) -> dict[str, str]:
    response.delete_cookie(key=container.settings.session_cookie_name, path="/")
    return {"message": "Signed out. You are now in guest mode."}


@router.get("/me", response_model=UserProfile)
def me(
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> UserProfile:
    if session.user_id:
        user = container.auth.get_user(session.user_id)
        if user:
            return user
    return UserProfile(
        id=session.session_id,
        email="guest@local",
        name="Guest",
        auth_provider="guest",
        is_guest=True,
    )


@router.get("/data-summary", response_model=AccountDataSummary)
def data_summary(
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> AccountDataSummary:
    return container.auth.get_data_summary(session.session_id, session.user_id)


@router.delete("/data", response_model=DeleteDataResponse)
def delete_my_data(
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> DeleteDataResponse:
    return container.auth.delete_user_data(session.session_id, session.user_id, delete_account=False)


@router.delete("/me", response_model=DeleteDataResponse)
def delete_my_account(
    response: Response,
    session: SessionContext = Depends(get_session),
    container: AppContainer = Depends(get_container),
) -> DeleteDataResponse:
    res = container.auth.delete_user_data(
        session.session_id,
        session.user_id,
        delete_account=bool(session.user_id),
    )
    response.delete_cookie(key=container.settings.session_cookie_name, path="/")
    return res
