import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import create_access_token, create_refresh_token, hash_password, hash_token
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.services.auth_service import AuthService


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def auth_service(db):
    service = AuthService(db)
    service.users = MagicMock()
    service.refresh_tokens = MagicMock()
    return service


def _make_user(**overrides) -> User:
    user = User(
        id=overrides.get("id", uuid.uuid4()),
        name=overrides.get("name", "Test User"),
        email=overrides.get("email", "test@example.com"),
        password_hash=overrides.get("password_hash", hash_password("password123")),
    )
    return user


def _make_refresh_row(user_id: uuid.UUID, refresh_token: str, *, revoked: bool = False) -> RefreshToken:
    row = RefreshToken(
        id=uuid.uuid4(),
        user_id=user_id,
        token_hash=hash_token(refresh_token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        revoked_at=datetime.now(timezone.utc) if revoked else None,
    )
    return row


class TestRegister:
    def test_register_success(self, auth_service, db):
        auth_service.users.get_by_email.return_value = None
        user = _make_user()
        auth_service.users.create.return_value = user

        result_user, tokens = auth_service.register(
            name="Test User",
            email="test@example.com",
            password="password123",
        )

        assert result_user is user
        assert tokens.access_token
        assert tokens.refresh_token
        auth_service.users.create.assert_called_once()
        auth_service.refresh_tokens.create.assert_called_once()
        db.commit.assert_called_once()
        db.refresh.assert_called_once_with(user)

    def test_register_duplicate_email(self, auth_service):
        auth_service.users.get_by_email.return_value = _make_user()

        with pytest.raises(ConflictError, match="already registered"):
            auth_service.register(
                name="Test User",
                email="test@example.com",
                password="password123",
            )

        auth_service.users.create.assert_not_called()


class TestLogin:
    def test_login_success(self, auth_service, db):
        user = _make_user(password_hash=hash_password("password123"))
        auth_service.users.get_by_email.return_value = user

        result_user, tokens = auth_service.login(
            email="test@example.com",
            password="password123",
        )

        assert result_user is user
        assert tokens.access_token
        assert tokens.refresh_token
        auth_service.refresh_tokens.create.assert_called_once()
        db.commit.assert_called_once()

    def test_login_wrong_password(self, auth_service):
        user = _make_user(password_hash=hash_password("password123"))
        auth_service.users.get_by_email.return_value = user

        with pytest.raises(UnauthorizedError, match="Invalid email or password"):
            auth_service.login(email="test@example.com", password="wrong")

        auth_service.refresh_tokens.create.assert_not_called()

    def test_login_unknown_email(self, auth_service):
        auth_service.users.get_by_email.return_value = None

        with pytest.raises(UnauthorizedError, match="Invalid email or password"):
            auth_service.login(email="missing@example.com", password="password123")


class TestRefresh:
    def test_refresh_rotates_token(self, auth_service, db):
        user = _make_user()
        refresh_token = create_refresh_token(str(user.id))
        token_row = _make_refresh_row(user.id, refresh_token)

        auth_service.refresh_tokens.get_by_hash.return_value = token_row
        auth_service.users.get_by_id.return_value = user
        auth_service.refresh_tokens.revoke.return_value = token_row

        result_user, tokens = auth_service.refresh(refresh_token)

        assert result_user is user
        assert tokens.refresh_token != refresh_token
        auth_service.refresh_tokens.revoke.assert_called_once_with(token_row)
        auth_service.refresh_tokens.create.assert_called_once()
        db.commit.assert_called_once()

    def test_refresh_rejects_revoked_token(self, auth_service):
        user = _make_user()
        refresh_token = create_refresh_token(str(user.id))
        token_row = _make_refresh_row(user.id, refresh_token, revoked=True)
        auth_service.refresh_tokens.get_by_hash.return_value = token_row

        with pytest.raises(UnauthorizedError, match="Invalid refresh token"):
            auth_service.refresh(refresh_token)

        auth_service.refresh_tokens.revoke.assert_not_called()

    def test_refresh_rejects_missing_db_row(self, auth_service):
        user = _make_user()
        refresh_token = create_refresh_token(str(user.id))
        auth_service.refresh_tokens.get_by_hash.return_value = None

        with pytest.raises(UnauthorizedError, match="Invalid refresh token"):
            auth_service.refresh(refresh_token)

    def test_refresh_rejects_expired_row(self, auth_service):
        user = _make_user()
        refresh_token = create_refresh_token(str(user.id))
        token_row = _make_refresh_row(user.id, refresh_token)
        token_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        auth_service.refresh_tokens.get_by_hash.return_value = token_row

        with pytest.raises(UnauthorizedError, match="Refresh token expired"):
            auth_service.refresh(refresh_token)


class TestLogout:
    def test_logout_revokes_token(self, auth_service, db):
        user = _make_user()
        refresh_token = create_refresh_token(str(user.id))
        token_row = _make_refresh_row(user.id, refresh_token)
        auth_service.refresh_tokens.get_by_hash.return_value = token_row

        auth_service.logout(refresh_token)

        auth_service.refresh_tokens.revoke.assert_called_once_with(token_row)
        db.commit.assert_called_once()

    def test_logout_without_token_is_noop(self, auth_service, db):
        auth_service.logout(None)

        auth_service.refresh_tokens.get_by_hash.assert_not_called()
        db.commit.assert_not_called()


class TestGetUserFromAccessToken:
    def test_success(self, auth_service):
        user = _make_user()
        access = create_access_token(str(user.id))
        auth_service.users.get_by_id.return_value = user

        assert auth_service.get_user_from_access_token(access) is user

    def test_invalid_token(self, auth_service):
        with pytest.raises(UnauthorizedError, match="Invalid or expired access token"):
            auth_service.get_user_from_access_token("not-a-jwt")
