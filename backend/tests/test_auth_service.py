from datetime import UTC, datetime, timedelta

import pytest

from app.core.exceptions import (
    AccountDisabled,
    EmailTaken,
    InvalidAuthInput,
    InvalidCredentials,
    Unauthenticated,
)
from app.services.auth_service import AuthService, normalize_email
from app.utils.tokens import hash_session_token
from tests.fakes import FakeAuthSessionRepo, FakeDb, FakeUserRepo


@pytest.fixture
def env():
    db = FakeDb()
    users = FakeUserRepo()
    sessions = FakeAuthSessionRepo()
    service = AuthService(db, users=users, sessions=sessions, session_ttl_days=30)
    return db, users, sessions, service


@pytest.mark.asyncio
async def test_register_normalizes_email_and_issues_session(env):
    db, _, sessions, service = env
    user, token = await service.register("  Alice@Example.COM ", "s3cret-pass", "Alice")
    assert user.email == "alice@example.com"
    assert user.display_name == "Alice"
    assert user.password_hash != "s3cret-pass"
    assert db.commits == 1
    assert len(sessions.items) == 1
    assert hash_session_token(token) in sessions.items

    loaded = await service.authenticate(token)
    assert loaded.id == user.id


@pytest.mark.asyncio
async def test_register_rejects_duplicate_email(env):
    _, _, _, service = env
    await service.register("alice@example.com", "s3cret-pass")
    with pytest.raises(EmailTaken):
        await service.register("ALICE@example.com", "another-pass")


@pytest.mark.asyncio
@pytest.mark.parametrize("email", ["", "not-an-email", "a@b", "a b@c.com"])
async def test_register_rejects_invalid_email(env, email):
    _, _, _, service = env
    with pytest.raises(InvalidAuthInput):
        await service.register(email, "s3cret-pass")


@pytest.mark.asyncio
async def test_register_rejects_short_password(env):
    _, _, _, service = env
    with pytest.raises(InvalidAuthInput):
        await service.register("alice@example.com", "short")


@pytest.mark.asyncio
async def test_login_with_valid_and_invalid_credentials(env):
    db, _, _, service = env
    user, _ = await service.register("alice@example.com", "s3cret-pass")
    logged_in, token = await service.login("ALICE@example.com", "s3cret-pass")
    assert logged_in.id == user.id
    assert db.commits == 2

    with pytest.raises(InvalidCredentials):
        await service.login("alice@example.com", "wrong-pass")
    with pytest.raises(InvalidCredentials):
        await service.login("nobody@example.com", "s3cret-pass")
    assert (await service.authenticate(token)).id == user.id


@pytest.mark.asyncio
async def test_login_rejects_disabled_account(env):
    _, users, _, service = env
    user, _ = await service.register("alice@example.com", "s3cret-pass")
    users.users[user.id].is_active = False
    with pytest.raises(AccountDisabled):
        await service.login("alice@example.com", "s3cret-pass")


@pytest.mark.asyncio
async def test_authenticate_rejects_missing_unknown_and_expired_token(env):
    db, _, sessions, service = env
    with pytest.raises(Unauthenticated):
        await service.authenticate(None)
    with pytest.raises(Unauthenticated):
        await service.authenticate("unknown-token")

    _, token = await service.register("alice@example.com", "s3cret-pass")
    token_hash = hash_session_token(token)
    sessions.items[token_hash].expires_at = datetime.now(UTC) - timedelta(seconds=1)
    with pytest.raises(Unauthenticated):
        await service.authenticate(token)
    assert token_hash not in sessions.items
    assert db.commits == 2


@pytest.mark.asyncio
async def test_logout_deletes_session(env):
    _, _, sessions, service = env
    _, token = await service.register("alice@example.com", "s3cret-pass")
    await service.logout(token)
    assert sessions.items == {}
    with pytest.raises(Unauthenticated):
        await service.authenticate(token)


def test_normalize_email():
    assert normalize_email("  Foo@Bar.COM ") == "foo@bar.com"
