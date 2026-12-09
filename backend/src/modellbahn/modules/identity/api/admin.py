"""Staff login for the admin area: ``/api/v1/admin/auth``. There is no self-registration."""

from fastapi import APIRouter, Depends, Request, Response, status

from modellbahn.modules.identity.api.deps import (
    STAFF_COOKIE,
    CurrentStaff,
    IdentityServiceDep,
    SettingsDep,
    StaffSessionToken,
    limit_auth_requests,
)
from modellbahn.modules.identity.api.errors import password_field
from modellbahn.modules.identity.api.schemas import (
    PasswordChangeIn,
    StaffLoginIn,
    StaffOut,
    TotpDisableIn,
    TotpEnableIn,
    TotpSetupOut,
)
from modellbahn.modules.identity.domain.model import AccountKind
from modellbahn.platform import totp
from modellbahn.platform.errors import problems

router = APIRouter(prefix="/admin/auth", tags=["admin-auth"])

_NOT_AUTHENTICATED = {401: ["not_authenticated"]}


@router.post(
    "/session",
    operation_id="staffLogin",
    summary="Log in to the admin area",
    responses=problems(
        {400: ["invalid_totp_code"], 401: ["invalid_credentials", "totp_required"]},
        rate_limited=True,
    ),
    dependencies=[Depends(limit_auth_requests)],
)
async def staff_login(
    body: StaffLoginIn,
    request: Request,
    response: Response,
    service: IdentityServiceDep,
    settings: SettingsDep,
) -> StaffOut:
    """Sets the ``mb_admin`` cookie. Locked accounts answer like wrong credentials.

    With a second factor, a login without ``code`` answers 401 ``totp_required``; the
    form then asks for the code and sends everything again.
    """
    started = await service.login(
        kind=AccountKind.STAFF,
        email=body.email,
        password=body.password,
        user_agent=request.headers.get("user-agent"),
        code=body.code,
    )
    STAFF_COOKIE.set(response, started.token, secure=settings.cookie_secure)
    return StaffOut.from_account(started.account)


@router.delete(
    "/session",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    operation_id="staffLogout",
    summary="Log out of the admin area",
    responses=problems(validated=False),
)
async def staff_logout(
    response: Response,
    service: IdentityServiceDep,
    settings: SettingsDep,
    token: StaffSessionToken,
) -> None:
    """Ends the session and clears the cookie. Idempotent."""
    if token:
        await service.logout(kind=AccountKind.STAFF, token=token)
    STAFF_COOKIE.clear(response, secure=settings.cookie_secure)


@router.get(
    "/me",
    operation_id="getStaffAccount",
    summary="The logged-in staff member's account and role",
    responses=problems(_NOT_AUTHENTICATED, unsafe=False, validated=False),
)
async def get_staff_account(auth: CurrentStaff) -> StaffOut:
    return StaffOut.from_account(auth.account)


@router.post(
    "/password",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    operation_id="changeStaffPassword",
    summary="Change the password",
    responses=problems({400: ["invalid_password"], **_NOT_AUTHENTICATED}),
)
async def change_staff_password(
    body: PasswordChangeIn, auth: CurrentStaff, service: IdentityServiceDep
) -> None:
    """Ends every other admin session of the account; the worker mails a notice."""
    with password_field("new_password"):
        await service.change_password(
            account_id=auth.account.id,
            session_token_hash=auth.session_token_hash,
            current_password=body.current_password,
            new_password=body.new_password,
        )


@router.post(
    "/totp/setup",
    operation_id="startStaffTotpSetup",
    summary="A new secret and QR code for the authenticator app",
    responses=problems(_NOT_AUTHENTICATED, validated=False),
)
async def start_staff_totp_setup(auth: CurrentStaff, settings: SettingsDep) -> TotpSetupOut:
    """Stores nothing: the secret counts only once ``enableStaffTotp`` confirms it."""
    secret = totp.new_secret()
    uri = totp.provisioning_uri(secret, account=auth.account.email, issuer=settings.shop_name)
    return TotpSetupOut(secret=secret, uri=uri, qr_svg=totp.qr_svg(uri))


@router.put(
    "/totp",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    operation_id="enableStaffTotp",
    summary="Switch on the second login factor",
    responses=problems(
        {400: ["invalid_password", "invalid_totp_code"], **_NOT_AUTHENTICATED}, rate_limited=True
    ),
    dependencies=[Depends(limit_auth_requests)],
)
async def enable_staff_totp(
    body: TotpEnableIn, auth: CurrentStaff, service: IdentityServiceDep
) -> None:
    """Ends every other admin session of the account."""
    await service.enable_totp(
        account_id=auth.account.id,
        session_token_hash=auth.session_token_hash,
        current_password=body.current_password,
        secret=body.secret,
        code=body.code,
    )


@router.post(
    "/totp/disable",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    operation_id="disableStaffTotp",
    summary="Switch off the second login factor",
    responses=problems(
        {400: ["invalid_password", "invalid_totp_code"], **_NOT_AUTHENTICATED}, rate_limited=True
    ),
    dependencies=[Depends(limit_auth_requests)],
)
async def disable_staff_totp(
    body: TotpDisableIn, auth: CurrentStaff, service: IdentityServiceDep
) -> None:
    await service.disable_totp(
        account_id=auth.account.id, current_password=body.current_password, code=body.code
    )
