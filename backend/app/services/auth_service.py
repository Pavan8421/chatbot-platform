import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.user import User
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.repositories.user_repository import UserRepository


logger = logging.getLogger(__name__)


@dataclass
class TokenPair:
    access_token: str
    refresh_token: str


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)
        self.refresh_tokens = RefreshTokenRepository(db)

    def register(self, *, name: str, email: str, password: str) -> tuple[User, TokenPair]:
        if self.users.get_by_email(email):
            logger.warning(
                "Registration rejected because account already exists",
                extra={"action": "register"},
            )
            raise ConflictError("Email is already registered")

        user = self.users.create(
            name=name,
            email=email,
            password_hash=hash_password(password),
        )
        tokens = self._issue_tokens(user)
        self._commit(action="register", user_id=user.id)
        self.db.refresh(user)
        logger.info(
            "User registration completed",
            extra={"action": "register", "user_id": str(user.id)},
        )
        return user, tokens

    def login(self, *, email: str, password: str) -> tuple[User, TokenPair]:
        user = self.users.get_by_email(email)
        if user is None or not verify_password(password, user.password_hash):
            logger.warning(
                "Login rejected because credentials are invalid",
                extra={"action": "login"},
            )
            raise UnauthorizedError("Invalid email or password")

        tokens = self._issue_tokens(user)
        self._commit(action="login", user_id=user.id)
        self.db.refresh(user)
        logger.info(
            "User login completed",
            extra={"action": "login", "user_id": str(user.id)},
        )
        return user, tokens

    def refresh(self, refresh_token: str) -> tuple[User, TokenPair]:
        try:
            payload = self._decode_refresh(refresh_token)
        except UnauthorizedError:
            logger.warning(
                "Token refresh rejected because token is invalid",
                extra={"action": "token_refresh"},
            )
            raise
        token_row = self.refresh_tokens.get_by_hash(hash_token(refresh_token))
        if token_row is None or token_row.revoked_at is not None:
            logger.warning(
                "Token refresh rejected because token is not active",
                extra={"action": "token_refresh"},
            )
            raise UnauthorizedError("Invalid refresh token")

        expires_at = token_row.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            logger.warning(
                "Token refresh rejected because token expired",
                extra={"action": "token_refresh"},
            )
            raise UnauthorizedError("Refresh token expired")

        user_id = uuid.UUID(str(payload["sub"]))
        if token_row.user_id != user_id:
            logger.warning(
                "Token refresh rejected because subject does not match",
                extra={"action": "token_refresh"},
            )
            raise UnauthorizedError("Invalid refresh token")

        user = self.users.get_by_id(user_id)
        if user is None:
            logger.warning(
                "Token refresh rejected because user was not found",
                extra={"action": "token_refresh", "user_id": str(user_id)},
            )
            raise UnauthorizedError("User not found")

        self.refresh_tokens.revoke(token_row)
        tokens = self._issue_tokens(user)
        self._commit(action="token_refresh", user_id=user.id)
        self.db.refresh(user)
        logger.info(
            "Token refresh completed",
            extra={"action": "token_refresh", "user_id": str(user.id)},
        )
        return user, tokens

    def logout(self, refresh_token: str | None) -> None:
        if not refresh_token:
            logger.debug(
                "Logout completed without refresh token",
                extra={"action": "logout"},
            )
            return

        token_row = self.refresh_tokens.get_by_hash(hash_token(refresh_token))
        if token_row is not None:
            self.refresh_tokens.revoke(token_row)
            self._commit(action="logout", user_id=token_row.user_id)
            logger.info(
                "User logout completed",
                extra={"action": "logout", "user_id": str(token_row.user_id)},
            )
        else:
            logger.debug(
                "Logout completed with unknown refresh token",
                extra={"action": "logout"},
            )

    def get_user_from_access_token(self, access_token: str) -> User:
        try:
            payload = decode_token(access_token)
        except ValueError as exc:
            raise UnauthorizedError("Invalid or expired access token") from exc

        if payload.get("type") != "access":
            raise UnauthorizedError("Invalid access token")

        try:
            user_id = uuid.UUID(str(payload["sub"]))
        except (KeyError, ValueError) as exc:
            raise UnauthorizedError("Invalid access token") from exc

        user = self.users.get_by_id(user_id)
        if user is None:
            raise UnauthorizedError("User not found")
        return user

    def _issue_tokens(self, user: User) -> TokenPair:
        subject = str(user.id)
        access_token = create_access_token(subject)
        refresh_token = create_refresh_token(subject)

        settings = get_settings()
        expires_at = datetime.now(timezone.utc) + timedelta(
            days=settings.refresh_token_expire_days
        )
        self.refresh_tokens.create(
            user_id=user.id,
            token_hash=hash_token(refresh_token),
            expires_at=expires_at,
        )
        return TokenPair(access_token=access_token, refresh_token=refresh_token)

    def _decode_refresh(self, refresh_token: str) -> dict:
        try:
            payload = decode_token(refresh_token)
        except ValueError as exc:
            raise UnauthorizedError("Invalid or expired refresh token") from exc

        if payload.get("type") != "refresh":
            raise UnauthorizedError("Invalid refresh token")
        return payload

    def _commit(self, *, action: str, user_id: uuid.UUID) -> None:
        try:
            self.db.commit()
        except Exception:
            self.db.rollback()
            logger.exception(
                "Database transaction failed during authentication operation",
                extra={"action": action, "user_id": str(user_id)},
            )
            raise
