from fastapi import APIRouter, Depends, Request, Response, status

from app.api.deps import get_auth_service, get_current_user, get_rate_limit_service
from app.core.client_ip import resolve_client_ip
from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError
from app.core.security import REFRESH_COOKIE_NAME
from app.models.user import User
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserResponse
from app.services.auth_service import AuthService
from app.services.rate_limit_service import RateLimitService

router = APIRouter(prefix="/auth", tags=["auth"])


def get_client_ip(request: Request) -> str:
    settings = get_settings()
    return resolve_client_ip(
        request,
        trusted_proxy_cidrs=settings.trusted_proxy_cidr_list,
    )


def set_refresh_cookie(response: Response, refresh_token: str) -> None:
    settings = get_settings()
    max_age = settings.refresh_token_expire_days * 24 * 60 * 60
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.app_env != "development",
        samesite="lax",
        max_age=max_age,
        path="/api/v1/auth",
    )


def clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/api/v1/auth",
        secure=settings.app_env != "development",
        samesite="lax",
        httponly=True,
    )


def get_refresh_token_from_request(request: Request) -> str:
    token = request.cookies.get(REFRESH_COOKIE_NAME)
    if not token:
        raise UnauthorizedError("Refresh token missing")
    return token


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest,
    response: Response,
    request: Request,
    auth_service: AuthService = Depends(get_auth_service),
    rate_limiter: RateLimitService = Depends(get_rate_limit_service),
) -> AuthResponse:
    rate_limiter.check_register(get_client_ip(request))
    user, tokens = auth_service.register(
        name=payload.name,
        email=str(payload.email),
        password=payload.password,
    )
    set_refresh_cookie(response, tokens.refresh_token)
    return AuthResponse(
        access_token=tokens.access_token,
        user=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    response: Response,
    request: Request,
    auth_service: AuthService = Depends(get_auth_service),
    rate_limiter: RateLimitService = Depends(get_rate_limit_service),
) -> AuthResponse:
    rate_limiter.check_login(get_client_ip(request))
    user, tokens = auth_service.login(
        email=str(payload.email),
        password=payload.password,
    )
    set_refresh_cookie(response, tokens.refresh_token)
    return AuthResponse(
        access_token=tokens.access_token,
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.post("/refresh", response_model=AuthResponse)
def refresh(
    request: Request,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
    rate_limiter: RateLimitService = Depends(get_rate_limit_service),
) -> AuthResponse:
    rate_limiter.check_refresh(get_client_ip(request))
    refresh_token = get_refresh_token_from_request(request)
    user, tokens = auth_service.refresh(refresh_token)
    set_refresh_cookie(response, tokens.refresh_token)
    return AuthResponse(
        access_token=tokens.access_token,
        user=UserResponse.model_validate(user),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
) -> None:
    refresh_token = request.cookies.get(REFRESH_COOKIE_NAME)
    auth_service.logout(refresh_token)
    clear_refresh_cookie(response)
