"""The second login factor of staff accounts (ADR 0059), against PostgreSQL."""

from datetime import timedelta

import pytest

from modellbahn.modules.identity.application.services import IdentityService
from modellbahn.modules.identity.domain.errors import (
    InvalidCredentialsError,
    InvalidTotpCodeError,
    NotAuthenticatedError,
    TotpRequiredError,
)
from modellbahn.modules.identity.domain.model import LOCKOUT_THRESHOLD, AccountKind, StaffRole
from modellbahn.platform import totp
from modellbahn.platform.clock import FixedClock
from modellbahn.platform.security import hash_token

EMAIL = "chefin@example.org"
PASSWORD = "ein-sicheres-Passwort"


async def _staff_with_totp(identity: IdentityService, clock: FixedClock) -> tuple[str, str]:
    """Creates the account, switches on the factor; returns secret and the login token."""
    await identity.create_staff(
        email=EMAIL, display_name="Chefin", role=StaffRole.OWNER, password=PASSWORD
    )
    started = await identity.login(
        kind=AccountKind.STAFF, email=EMAIL, password=PASSWORD, user_agent=None
    )
    secret = totp.new_secret()
    await identity.enable_totp(
        account_id=started.account.id,
        session_token_hash=hash_token(started.token),
        current_password=PASSWORD,
        secret=secret,
        code=totp.code_at(secret, totp.time_step(clock.now())),
    )
    clock.advance(timedelta(seconds=30))
    return secret, started.token


def _code(secret: str, clock: FixedClock) -> str:
    return totp.code_at(secret, totp.time_step(clock.now()))


async def test_after_enabling_a_login_needs_the_current_code(
    identity: IdentityService, clock: FixedClock
) -> None:
    secret, token = await _staff_with_totp(identity, clock)
    # The session that switched it on stays.
    assert (await identity.authenticate(kind=AccountKind.STAFF, token=token)).account.totp_enabled

    with pytest.raises(TotpRequiredError):
        await identity.login(
            kind=AccountKind.STAFF, email=EMAIL, password=PASSWORD, user_agent=None
        )
    with pytest.raises(InvalidCredentialsError):
        await identity.login(
            kind=AccountKind.STAFF, email=EMAIL, password="falsch-falsch", user_agent=None
        )

    code = _code(secret, clock)
    started = await identity.login(
        kind=AccountKind.STAFF, email=EMAIL, password=PASSWORD, user_agent=None, code=code
    )
    assert started.account.totp_enabled
    # The same code never counts twice.
    with pytest.raises(InvalidTotpCodeError):
        await identity.login(
            kind=AccountKind.STAFF, email=EMAIL, password=PASSWORD, user_agent=None, code=code
        )


async def test_wrong_codes_lock_the_account_like_wrong_passwords(
    identity: IdentityService, clock: FixedClock
) -> None:
    secret, _ = await _staff_with_totp(identity, clock)
    for _ in range(LOCKOUT_THRESHOLD):
        with pytest.raises(InvalidTotpCodeError):
            await identity.login(
                kind=AccountKind.STAFF,
                email=EMAIL,
                password=PASSWORD,
                user_agent=None,
                code="000000",
            )
    with pytest.raises(InvalidCredentialsError):
        await identity.login(
            kind=AccountKind.STAFF,
            email=EMAIL,
            password=PASSWORD,
            user_agent=None,
            code=_code(secret, clock),
        )


async def test_enabling_needs_a_matching_code_and_ends_other_sessions(
    identity: IdentityService, clock: FixedClock
) -> None:
    await identity.create_staff(
        email=EMAIL, display_name="Chefin", role=StaffRole.OWNER, password=PASSWORD
    )
    first = await identity.login(
        kind=AccountKind.STAFF, email=EMAIL, password=PASSWORD, user_agent=None
    )
    other = await identity.login(
        kind=AccountKind.STAFF, email=EMAIL, password=PASSWORD, user_agent=None
    )
    secret = totp.new_secret()
    with pytest.raises(InvalidTotpCodeError):
        await identity.enable_totp(
            account_id=first.account.id,
            session_token_hash=hash_token(first.token),
            current_password=PASSWORD,
            secret=secret,
            code="000000",
        )
    await identity.enable_totp(
        account_id=first.account.id,
        session_token_hash=hash_token(first.token),
        current_password=PASSWORD,
        secret=secret,
        code=_code(secret, clock),
    )
    await identity.authenticate(kind=AccountKind.STAFF, token=first.token)
    with pytest.raises(NotAuthenticatedError):
        await identity.authenticate(kind=AccountKind.STAFF, token=other.token)


async def test_disabling_and_the_cli_reset_bring_back_the_password_only_login(
    identity: IdentityService, clock: FixedClock
) -> None:
    secret, token = await _staff_with_totp(identity, clock)
    account_id = (await identity.authenticate(kind=AccountKind.STAFF, token=token)).account.id
    with pytest.raises(InvalidTotpCodeError):
        await identity.disable_totp(account_id=account_id, current_password=PASSWORD, code="000000")
    await identity.disable_totp(
        account_id=account_id, current_password=PASSWORD, code=_code(secret, clock)
    )
    await identity.login(kind=AccountKind.STAFF, email=EMAIL, password=PASSWORD, user_agent=None)

    secret, token = await _staff_with_totp_again(identity, clock)
    await identity.reset_staff_totp(email=EMAIL)
    with pytest.raises(NotAuthenticatedError):
        await identity.authenticate(kind=AccountKind.STAFF, token=token)
    await identity.login(kind=AccountKind.STAFF, email=EMAIL, password=PASSWORD, user_agent=None)


async def _staff_with_totp_again(identity: IdentityService, clock: FixedClock) -> tuple[str, str]:
    started = await identity.login(
        kind=AccountKind.STAFF, email=EMAIL, password=PASSWORD, user_agent=None
    )
    secret = totp.new_secret()
    await identity.enable_totp(
        account_id=started.account.id,
        session_token_hash=hash_token(started.token),
        current_password=PASSWORD,
        secret=secret,
        code=_code(secret, clock),
    )
    return secret, started.token
