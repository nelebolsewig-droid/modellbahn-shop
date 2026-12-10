"""The fair's iPad (ADR 0058): started in the Stellwerk, then the customer orders on it.

The device carries the ``mb_kiosk`` cookie instead of a staff session. It opens these
routes only: the order form and its prices. Ending it (or a fair day passing) locks it.
"""

from typing import Annotated, Final
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, Security, status
from fastapi.security import APIKeyCookie

from modellbahn.modules.sales.api.deps import (
    PRIVATE_CACHE_CONTROL,
    CheckoutServiceDep,
    IdempotencyKey,
    OrderManager,
    OrderViewer,
    SettingsDep,
    limit_checkouts,
)
from modellbahn.modules.sales.api.errors import STAFF_ACCESS
from modellbahn.modules.sales.api.schemas import (
    CartOut,
    FairWishListOut,
    FairWishOut,
    KioskOrderIn,
    KioskOrderOut,
    KioskOut,
    KioskQuoteIn,
    KioskWishIn,
    ShopWishIn,
    ShopWishOut,
    TotalsOut,
)
from modellbahn.modules.sales.application.checkout import FairOrderRequest
from modellbahn.modules.sales.application.kiosks import KioskService
from modellbahn.modules.sales.domain.kiosks import KIOSK_LIFETIME, Kiosk
from modellbahn.platform.errors import problems
from modellbahn.platform.http import app_state

KIOSK_COOKIE_NAME: Final = "mb_kiosk"
KIOSK_ACCESS: Final = {403: ["kiosk_not_active"]}

kiosk_cookie = APIKeyCookie(
    name=KIOSK_COOKIE_NAME,
    scheme_name="kioskCookie",
    description="The fair's iPad (set by startKiosk in the Stellwerk).",
    auto_error=False,
)
KioskToken = Annotated[str | None, Security(kiosk_cookie)]


def get_kiosk_service(request: Request) -> KioskService:
    return app_state(request, "kiosk_service", KioskService)


KioskServiceDep = Annotated[KioskService, Depends(get_kiosk_service)]


async def running_kiosk(token: KioskToken, service: KioskServiceDep) -> Kiosk:
    """The device's running kiosk; 403 ``kiosk_not_active`` otherwise."""
    return await service.check(token)


RunningKiosk = Annotated[Kiosk, Depends(running_kiosk)]

admin_router = APIRouter(prefix="/admin/kiosk", tags=["admin-kiosk"])
router = APIRouter(prefix="/kiosk", tags=["kiosk"])
shop_router = APIRouter(prefix="/wishes", tags=["kiosk"])


def _private(response: Response) -> None:
    response.headers["Cache-Control"] = PRIVATE_CACHE_CONTROL


@admin_router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    operation_id="startKiosk",
    summary="Make this device the fair's iPad",
    responses=problems(STAFF_ACCESS),
)
async def start_kiosk(
    staff: OrderViewer,
    service: KioskServiceDep,
    settings: SettingsDep,
    response: Response,
) -> KioskOut:
    """Sets the kiosk cookie for one fair day. The Stellwerk logs the staff member out on
    this device right after, so the customer holding it reaches nothing else."""
    token, expires_at = await service.start(staff.id)
    response.set_cookie(
        key=KIOSK_COOKIE_NAME,
        value=token,
        max_age=int(KIOSK_LIFETIME.total_seconds()),
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="strict",
    )
    _private(response)
    return KioskOut(
        expires_at=expires_at,
        bank_transfer=settings.bank_account is not None,
        fair_name=await service.fair_name(),
    )


@router.get(
    "",
    operation_id="getKiosk",
    summary="Whether this device is the fair's iPad",
    responses=problems(KIOSK_ACCESS),
)
async def get_kiosk(
    kiosk: RunningKiosk, service: KioskServiceDep, settings: SettingsDep, response: Response
) -> KioskOut:
    _private(response)
    return KioskOut(
        expires_at=kiosk.expires_at,
        bank_transfer=settings.bank_account is not None,
        fair_name=await service.fair_name(),
    )


@router.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="endKiosk",
    summary="Lock the fair's iPad again",
)
async def end_kiosk(
    token: KioskToken, service: KioskServiceDep, settings: SettingsDep, response: Response
) -> None:
    """Ends the token and removes the cookie; works without a running kiosk too."""
    await service.end(token)
    response.delete_cookie(
        key=KIOSK_COOKIE_NAME,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="strict",
    )


@router.post(
    "/quote",
    operation_id="quoteKiosk",
    summary="Price what the customer picked on the fair's iPad",
    responses=problems({**KIOSK_ACCESS, 422: ["validation_failed"]}),
)
async def quote_kiosk(
    body: KioskQuoteIn, _: RunningKiosk, service: KioskServiceDep, response: Response
) -> CartOut:
    """Today's prices and availability, with shipping to ``country_code``; nothing is kept."""
    _private(response)
    view = await service.quote(
        [(line.variant_id, line.quantity) for line in body.lines], body.country_code
    )
    return CartOut.from_view(view)


@router.post(
    "/orders",
    status_code=status.HTTP_201_CREATED,
    operation_id="placeKioskOrder",
    summary="Order on the fair's iPad",
    responses=problems(
        {
            **KIOSK_ACCESS,
            409: [
                "cart_items_unavailable",
                "insufficient_stock",
                "price_changed",
                "idempotency_key_reused",
            ],
        },
        rate_limited=True,
    ),
    dependencies=[Depends(limit_checkouts)],
)
async def place_kiosk_order(
    body: KioskOrderIn,
    idempotency_key: IdempotencyKey,
    _: RunningKiosk,
    service: CheckoutServiceDep,
    response: Response,
) -> KioskOrderOut:
    """The order lands in the Stellwerk like a shop order, marked as taken at the fair. It
    waits for the payment at the stand, or for the transfer; the staff book either."""
    result = await service.place_fair_order(
        request=FairOrderRequest(
            lines=tuple((line.variant_id, line.quantity) for line in body.lines),
            email=body.email,
            address=body.address.to_input(),
            payment=body.payment,
            expected_total_cents=body.expected_total_cents,
        ),
        idempotency_key=idempotency_key,
    )
    _private(response)
    order = result.details.order
    return KioskOrderOut(
        number=order.number,
        email=order.email,
        payment=body.payment,
        totals=TotalsOut(
            subtotal_cents=order.subtotal_cents,
            shipping_cents=order.shipping_cents,
            total_cents=order.total_cents,
            tax_cents=order.tax_cents,
        ),
    )


@router.post(
    "/wishes",
    status_code=status.HTTP_201_CREATED,
    operation_id="placeKioskWish",
    summary="Note a model the shop does not offer (Sonderwunsch)",
    responses=problems({**KIOSK_ACCESS, 422: ["validation_failed"]}, rate_limited=True),
    dependencies=[Depends(limit_checkouts)],
)
async def place_kiosk_wish(
    body: KioskWishIn, kiosk: RunningKiosk, service: KioskServiceDep, response: Response
) -> FairWishOut:
    """No price and no order: the team sees it in the Stellwerk and gets back to the customer."""
    _private(response)
    wish = await service.wish(
        kiosk, name=body.name, email=body.email, phone=body.phone, text=body.text
    )
    return FairWishOut.from_wish(wish)


@admin_router.post(
    "/wishes",
    status_code=status.HTTP_201_CREATED,
    operation_id="noteWish",
    summary="Note a Sonderwunsch a customer told on the phone or on WhatsApp",
    responses=problems({**STAFF_ACCESS, 422: ["validation_failed"]}),
)
async def note_wish(body: KioskWishIn, _: OrderManager, service: KioskServiceDep) -> FairWishOut:
    """The customer gets the same confirmation by e-mail as on the iPad."""
    wish = await service.note_wish(
        "phone", name=body.name, email=body.email, phone=body.phone, text=body.text
    )
    return FairWishOut.from_wish(wish)


@shop_router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    operation_id="placeShopWish",
    summary="Ask for a model the shop does not offer (Sonderanfertigung)",
    responses=problems({422: ["validation_failed"]}, rate_limited=True),
    dependencies=[Depends(limit_checkouts)],
)
async def place_shop_wish(
    body: ShopWishIn, service: KioskServiceDep, response: Response
) -> ShopWishOut:
    """No price and no order: the team gets an e-mail and answers the customer."""
    _private(response)
    if not body.website:
        await service.note_wish(
            "shop", name=body.name, email=body.email, phone=body.phone, text=body.text
        )
    # A bot that filled the trap hears the same as a person, so it learns nothing.
    return ShopWishOut(received=True)


@admin_router.get(
    "/wishes",
    operation_id="listKioskWishes",
    summary="All Sonderwünsche (fair, shop, phone), open ones first",
    responses=problems(STAFF_ACCESS),
)
async def list_kiosk_wishes(_: OrderViewer, service: KioskServiceDep) -> FairWishListOut:
    return FairWishListOut(items=[FairWishOut.from_wish(w) for w in await service.wishes()])


@admin_router.post(
    "/wishes/{wish_id}/done",
    operation_id="markKioskWishDone",
    summary="Mark a Sonderwunsch as answered",
    responses=problems({**STAFF_ACCESS, 404: ["wish_not_found"]}),
)
async def mark_kiosk_wish_done(
    wish_id: UUID, _: OrderManager, service: KioskServiceDep
) -> FairWishOut:
    return FairWishOut.from_wish(await service.mark_wish_done(wish_id))
