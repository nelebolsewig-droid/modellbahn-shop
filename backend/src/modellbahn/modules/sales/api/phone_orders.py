"""Orders the staff take on the phone or from a WhatsApp chat (ADR 0060).

Built on the fair's iPad (ADR 0058): the same picking and prices, but in the Stellwerk,
typed by the staff, with the customer's phone number and payment in advance or by link.
"""

from fastapi import APIRouter, Depends, Response, status

from modellbahn.modules.sales.api.deps import (
    PRIVATE_CACHE_CONTROL,
    CheckoutServiceDep,
    IdempotencyKey,
    OrderManager,
    limit_checkouts,
)
from modellbahn.modules.sales.api.errors import STAFF_ACCESS
from modellbahn.modules.sales.api.kiosk import KioskServiceDep
from modellbahn.modules.sales.api.schemas import (
    CartOut,
    KioskQuoteIn,
    PhoneOrderIn,
    PhoneOrderOptionsOut,
    PhoneOrderOut,
    TotalsOut,
)
from modellbahn.modules.sales.application.checkout import PhoneOrderRequest
from modellbahn.platform.errors import problems

router = APIRouter(prefix="/admin/phone-orders", tags=["admin-phone-orders"])


def _private(response: Response) -> None:
    response.headers["Cache-Control"] = PRIVATE_CACHE_CONTROL


@router.get(
    "",
    operation_id="getPhoneOrderOptions",
    summary="How a phone or WhatsApp order can be paid",
    responses=problems(STAFF_ACCESS),
)
async def get_phone_order_options(
    _: OrderManager, service: CheckoutServiceDep, response: Response
) -> PhoneOrderOptionsOut:
    _private(response)
    return PhoneOrderOptionsOut(
        bank_transfer=service.offers_bank_transfer, pay_by_link=service.takes_payments_online
    )


@router.post(
    "/quote",
    operation_id="quotePhoneOrder",
    summary="Price what the customer asked for on the phone or in WhatsApp",
    responses=problems({**STAFF_ACCESS, 422: ["validation_failed"]}),
)
async def quote_phone_order(
    body: KioskQuoteIn, _: OrderManager, service: KioskServiceDep, response: Response
) -> CartOut:
    """Today's prices and availability, with shipping to ``country_code``; nothing is kept."""
    _private(response)
    view = await service.quote(
        [(line.variant_id, line.quantity) for line in body.lines], body.country_code
    )
    return CartOut.from_view(view)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    operation_id="placePhoneOrder",
    summary="Take an order on the phone or from WhatsApp",
    responses=problems(
        {
            **STAFF_ACCESS,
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
async def place_phone_order(
    body: PhoneOrderIn,
    idempotency_key: IdempotencyKey,
    _: OrderManager,
    service: CheckoutServiceDep,
    response: Response,
) -> PhoneOrderOut:
    """The order lands under „Bestellungen“ like a shop order, marked „Telefon“ or
    „WhatsApp“; the customer gets the confirmation by e-mail."""
    result = await service.place_phone_order(
        request=PhoneOrderRequest(
            via=body.via,
            lines=tuple((line.variant_id, line.quantity) for line in body.lines),
            email=body.email,
            phone=body.phone,
            address=body.address.to_input(),
            payment=body.payment,
            expected_total_cents=body.expected_total_cents,
        ),
        idempotency_key=idempotency_key,
    )
    _private(response)
    order = result.details.order
    return PhoneOrderOut(
        id=order.id,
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
