"""Use cases of the checkout: turn the cart into an order, and pay for it.

Both requests carry an ``Idempotency-Key``. It is stored with the order or the payment,
in the same transaction, together with a fingerprint of the request: repeating the
request returns what the first one did, a different request with the same key is
refused. A double click or a retry after a lost answer thus never orders or charges twice.

With SumUp the payment begins here and ends on SumUp's page (ADR 0019): the order then
carries a pending payment with the page's address, and :mod:`.payments` learns the outcome.
"""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Final
from uuid import UUID

from modellbahn.modules.sales.application.cart import price_cart
from modellbahn.modules.sales.application.common import (
    OrderDetails,
    UnitOfWorkFactory,
    fingerprint,
    order_details,
)
from modellbahn.modules.sales.application.payments import close_page, settle
from modellbahn.modules.sales.application.ports import (
    PaymentGateway,
    PaymentRequest,
    SalesUnitOfWork,
)
from modellbahn.modules.sales.domain.errors import (
    AddressNotFoundError,
    CartItemsUnavailableError,
    CheckoutClosedError,
    EmptyCartError,
    IdempotencyKeyReusedError,
    InsufficientStockError,
    InvalidFieldError,
    OrderNotFoundError,
    OrderNotPayableError,
    PriceChangedError,
)
from modellbahn.modules.sales.domain.model import (
    ADDRESS_BOOK_MAX_SIZE,
    AT_STAND,
    BANK_TRANSFER,
    TAKEN_VIA,
    Cart,
    CustomerAddress,
    Order,
    OrderStatus,
    PostalAddress,
    PricedItem,
    Totals,
    normalize_email,
    order_number,
)
from modellbahn.platform.clock import Clock
from modellbahn.platform.ids import new_id
from modellbahn.platform.security import generate_token
from modellbahn.platform.uow import UniqueViolationError


@dataclass(frozen=True, slots=True)
class AddressInput:
    recipient: str
    street: str
    postal_code: str
    city: str
    country_code: str

    def to_address(self) -> PostalAddress:
        return PostalAddress.create(
            recipient=self.recipient,
            street=self.street,
            postal_code=self.postal_code,
            city=self.city,
            country_code=self.country_code,
        )


@dataclass(frozen=True, slots=True)
class CheckoutRequest:
    """What the customer confirmed on the review page.

    Guests give an e-mail address and an address; customers may pick an address from
    their book instead (``address_id``) or keep a new one there (``save_address``).
    ``expected_total_cents`` is the total the customer saw: if prices changed since,
    nothing is ordered.
    """

    expected_total_cents: int
    email: str | None = None
    address: AddressInput | None = None
    address_id: UUID | None = None
    save_address: bool = False


@dataclass(frozen=True, slots=True)
class FairOrderRequest:
    """What the customer typed on the fair's iPad (ADR 0058): what, where, how to pay."""

    lines: tuple[tuple[UUID, int], ...]
    email: str
    address: AddressInput
    payment: str
    """``stand`` (paid at the stand right away) or ``bank_transfer``."""
    expected_total_cents: int


@dataclass(frozen=True, slots=True)
class PhoneOrderRequest:
    """An order the staff took on the phone or from WhatsApp (ADR 0060)."""

    via: str
    """``phone`` or ``whatsapp``."""
    lines: tuple[tuple[UUID, int], ...]
    email: str
    address: AddressInput
    payment: str
    """``bank_transfer`` (payment in advance) or ``link`` (the customer pays online through
    the link in the confirmation, within 24 hours)."""
    expected_total_cents: int
    phone: str = ""


PAY_BY_LINK: Final = "link"


@dataclass(frozen=True, slots=True)
class Buyer:
    """The logged-in customer placing the order (absent for guests)."""

    account_id: UUID
    email: str


@dataclass(frozen=True, slots=True)
class CheckoutResult:
    details: OrderDetails
    replayed: bool
    """True if the key was seen before and this is the first request's order."""


def payment_page_path(public_token: str) -> str:
    """The shop's payment page of an order; the customer comes back here from the provider."""
    return f"/bestellung/{public_token}/bezahlen"


class CheckoutService:
    def __init__(
        self,
        *,
        uow_factory: UnitOfWorkFactory,
        clock: Clock,
        gateway: PaymentGateway,
        shop_url: str = "http://localhost:3000",
        bank_transfer: bool = False,
    ) -> None:
        self._uow = uow_factory
        self._clock = clock
        self._gateway = gateway
        self._shop_url = shop_url.rstrip("/")
        self._bank_transfer = bank_transfer
        """Payment in advance is offered (the shop's bank account is configured)."""

    @property
    def offers_bank_transfer(self) -> bool:
        return self._bank_transfer

    @property
    def takes_payments_online(self) -> bool:
        """A payment provider is set up: a link in the mail lets the customer pay online."""
        return self._gateway.takes_payments

    async def place_order(
        self,
        *,
        cart_id: UUID | None,
        request: CheckoutRequest,
        buyer: Buyer | None,
        idempotency_key: UUID,
    ) -> CheckoutResult:
        """Order what is in the cart, at today's prices; the cart is empty afterwards."""
        if not self._gateway.takes_payments:
            # An order nobody can pay would only wait 24 hours to be cancelled.
            raise CheckoutClosedError
        request_fingerprint = fingerprint(
            {
                "cart": cart_id,
                "buyer": buyer.account_id if buyer else None,
                "request": asdict(request),
            }
        )
        try:
            async with self._uow() as uow:
                # Lock the cart before looking for the key: a parallel request with the
                # same key then waits here, and finds the order once the first one is done
                # (instead of a cart it has just emptied).
                cart = await uow.carts.get(cart_id, for_update=True) if cart_id else None
                replay = await self._replay_checkout(uow, idempotency_key, request_fingerprint)
                if replay is not None:
                    return replay
                order = await self._place(
                    uow,
                    cart,
                    request,
                    buyer,
                    idempotency_key=idempotency_key,
                    request_fingerprint=request_fingerprint,
                )
                await uow.commit()
                return CheckoutResult(details=await order_details(uow, order), replayed=False)
        except UniqueViolationError as exc:
            if exc.constraint != "uq_orders_checkout_key":
                raise
        # A parallel request with the same key won the race; answer with its order.
        async with self._uow() as uow:
            replay = await self._replay_checkout(uow, idempotency_key, request_fingerprint)
            if replay is None:  # pragma: no cover - the winner committed before we failed
                raise RuntimeError("checkout key conflict without an order")
            return replay

    async def place_fair_order(
        self, *, request: FairOrderRequest, idempotency_key: UUID
    ) -> CheckoutResult:
        """An order the customer placed on the fair's iPad (ADR 0058).

        No cart of the shop's: the lines come with the request. The order counts as a fair
        sale and waits for its payment at the stand or by bank transfer, chosen right here;
        the staff book either by hand.
        """
        if request.payment == BANK_TRANSFER and not self._bank_transfer:
            raise InvalidFieldError("payment", "unknown", "no bank account configured")
        if request.payment not in {BANK_TRANSFER, AT_STAND}:
            raise InvalidFieldError("payment", "unknown", "not a payment method")

        def mark(order: Order) -> None:
            order.taken_at_fair = True

        return await self._place_by_hand(
            lines=request.lines,
            checkout=CheckoutRequest(
                expected_total_cents=request.expected_total_cents,
                email=request.email,
                address=request.address,
            ),
            payment=request.payment,
            mark=mark,
            request_fingerprint=fingerprint({"fair": asdict(request)}),
            idempotency_key=idempotency_key,
        )

    async def place_phone_order(
        self, *, request: PhoneOrderRequest, idempotency_key: UUID
    ) -> CheckoutResult:
        """An order the staff took on the phone or from WhatsApp (ADR 0060).

        Like the fair's iPad, but typed by the staff: the order counts in its own channel
        and keeps the customer's phone number. It waits for the transfer, or for the
        customer to pay online through the link in the confirmation.
        """
        if request.via not in TAKEN_VIA:
            raise InvalidFieldError("via", "unknown", "not a way of taking orders")
        if request.payment == BANK_TRANSFER and not self._bank_transfer:
            raise InvalidFieldError("payment", "unknown", "no bank account configured")
        if request.payment == PAY_BY_LINK and not self._gateway.takes_payments:
            raise InvalidFieldError("payment", "unknown", "no online payment configured")
        if request.payment not in {BANK_TRANSFER, PAY_BY_LINK}:
            raise InvalidFieldError("payment", "unknown", "not a payment method")

        def mark(order: Order) -> None:
            order.taken_via = request.via
            order.contact_phone = request.phone.strip()

        return await self._place_by_hand(
            lines=request.lines,
            checkout=CheckoutRequest(
                expected_total_cents=request.expected_total_cents,
                email=request.email,
                address=request.address,
            ),
            payment=request.payment,
            mark=mark,
            request_fingerprint=fingerprint({"by_hand": asdict(request)}),
            idempotency_key=idempotency_key,
        )

    async def _place_by_hand(
        self,
        *,
        lines: tuple[tuple[UUID, int], ...],
        checkout: CheckoutRequest,
        payment: str,
        mark: Callable[[Order], None],
        request_fingerprint: str,
        idempotency_key: UUID,
    ) -> CheckoutResult:
        """An order without a cart of the shop's: the lines come with the request."""
        now = self._clock.now()
        cart = Cart.start(now)
        for variant_id, quantity in lines:
            cart.set_quantity(variant_id, quantity, now)
        try:
            async with self._uow() as uow:
                replay = await self._replay_checkout(uow, idempotency_key, request_fingerprint)
                if replay is not None:
                    return replay
                order = await self._place(
                    uow,
                    cart,
                    checkout,
                    None,
                    idempotency_key=idempotency_key,
                    request_fingerprint=request_fingerprint,
                )
                mark(order)
                if payment in {AT_STAND, BANK_TRANSFER}:
                    choose = (
                        order.choose_stand_payment
                        if payment == AT_STAND
                        else order.choose_bank_transfer
                    )
                    events = choose(
                        payment_id=new_id(),
                        idempotency_key=new_id(),
                        request_fingerprint=request_fingerprint,
                        now=now,
                    )
                    uow.publish(*events)
                await uow.commit()
                return CheckoutResult(details=await order_details(uow, order), replayed=False)
        except UniqueViolationError as exc:
            if exc.constraint != "uq_orders_checkout_key":
                raise
        async with self._uow() as uow:
            replay = await self._replay_checkout(uow, idempotency_key, request_fingerprint)
            if replay is None:  # pragma: no cover - the winner committed before we failed
                raise RuntimeError("checkout key conflict without an order")
            return replay

    async def pay(self, *, public_token: str, method: str, idempotency_key: UUID) -> CheckoutResult:
        """Pay for the order: the test payment answers at once, SumUp on its page, a bank
        transfer within ten days (ADR 0022).

        A payment still open on the provider's page is asked about first; if it is still
        open, the order comes back with the same page instead of a second one. Choosing a
        bank transfer closes that page first. An order waiting for a transfer keeps waiting
        for it: it comes back as it is, whatever was asked.
        """
        if method == BANK_TRANSFER and not self._bank_transfer:
            raise InvalidFieldError("method", "unknown", "not a payment method")
        request_fingerprint = fingerprint({"order": public_token, "method": method})
        try:
            async with self._uow() as uow:
                order = await uow.orders.get_by_token(public_token, for_update=True)
                if order is None:
                    raise OrderNotFoundError
                replay = await self._replay_payment(
                    uow, order, idempotency_key, request_fingerprint
                )
                if replay is not None:
                    return replay
                # The row lock keeps a second payment attempt waiting until this one is
                # recorded; the order then refuses a payment it no longer needs.
                waiting = order.pending_payment
                if waiting is not None:
                    if waiting.by_hand:
                        pass  # Waits for the transfer or the stand: the same again.
                    elif method == BANK_TRANSFER:
                        # Off the provider's page to pay by transfer: close the page, or
                        # learn that the customer paid there after all.
                        await close_page(uow, order, self._gateway, self._clock)
                    else:
                        await settle(uow, order, self._gateway, self._clock)
                    # Still open: the same page or transfer again. Paid: nothing to pay.
                    if order.pending_payment is not None or (
                        order.status is not OrderStatus.PENDING_PAYMENT
                    ):
                        await uow.commit()
                        return CheckoutResult(
                            details=await order_details(uow, order), replayed=False
                        )
                await self._begin(
                    uow,
                    order,
                    method=method,
                    idempotency_key=idempotency_key,
                    request_fingerprint=request_fingerprint,
                )
                await uow.commit()
                return CheckoutResult(details=await order_details(uow, order), replayed=False)
        except UniqueViolationError as exc:
            if exc.constraint != "uq_payments_idempotency_key":
                raise
        async with self._uow() as uow:
            order = await uow.orders.get_by_token(public_token)
            if order is None:  # pragma: no cover - orders are never deleted
                raise OrderNotFoundError from None
            replay = await self._replay_payment(uow, order, idempotency_key, request_fingerprint)
            if replay is None:
                # The key was used for the payment of another order.
                raise IdempotencyKeyReusedError from None
            return replay

    async def _begin(
        self,
        uow: SalesUnitOfWork,
        order: Order,
        *,
        method: str,
        idempotency_key: UUID,
        request_fingerprint: str,
    ) -> None:
        if method == BANK_TRANSFER:
            uow.publish(
                *order.choose_bank_transfer(
                    payment_id=new_id(),
                    idempotency_key=idempotency_key,
                    request_fingerprint=request_fingerprint,
                    now=self._clock.now(),
                )
            )
            return
        due = order.payment_due_at
        if order.status is not OrderStatus.PENDING_PAYMENT or due is None:
            # Paid meanwhile (perhaps on the provider's page just now), or given up.
            raise OrderNotPayableError
        payment_id = new_id()
        start = await self._gateway.begin(
            PaymentRequest(
                payment_id=payment_id,
                order_number=order.number,
                amount_cents=order.total_cents,
                method=method,
                return_url=self._shop_url + payment_page_path(order.public_token),
                valid_until=due,
            )
        )
        uow.publish(
            *order.start_payment(
                start,
                payment_id=payment_id,
                idempotency_key=idempotency_key,
                request_fingerprint=request_fingerprint,
                now=self._clock.now(),
            )
        )

    async def _place(
        self,
        uow: SalesUnitOfWork,
        cart: Cart | None,
        request: CheckoutRequest,
        buyer: Buyer | None,
        *,
        idempotency_key: UUID,
        request_fingerprint: str,
    ) -> Order:
        now = self._clock.now()
        if cart is None or cart.is_expired(now) or not cart.lines:
            raise EmptyCartError
        priced = await price_cart(uow, cart)
        unavailable = [
            item.variant.variant_id for item in priced.items if not item.variant.purchasable
        ]
        if unavailable:
            raise CartItemsUnavailableError(unavailable)
        # Stock is only counted here; two customers may take the last piece at once.
        # Then the later one is backordered, and the workshop makes another.
        short = {
            item.variant.variant_id: item.free_units for item in priced.items if not item.available
        }
        if short:
            raise InsufficientStockError(short)
        if not priced.items:
            raise EmptyCartError

        address, book = await self._address(uow, request, buyer)
        email = buyer.email if buyer is not None else _guest_email(request.email)
        items = [
            PricedItem(
                variant_id=item.variant.variant_id,
                product_slug=item.variant.product_slug,
                sku=item.variant.sku,
                title=item.variant.title,
                scale_code=item.variant.scale_code,
                finish_code=item.variant.finish_code,
                unit_price_cents=item.variant.price_cents,
                quantity=item.quantity,
                image_asset_id=item.variant.image_asset_id,
            )
            for item in priced.items
        ]
        totals = Totals.of(sum(i.unit_price_cents * i.quantity for i in items), address.zone)
        if totals.total_cents != request.expected_total_cents:
            raise PriceChangedError(
                expected_cents=request.expected_total_cents, actual_cents=totals.total_cents
            )

        account_id = buyer.account_id if buyer else await uow.accounts.verified_customer(email)
        order, placed = Order.place(
            number=order_number(now.year, await uow.orders.next_serial()),
            public_token=generate_token(),
            items=items,
            email=email,
            address=address,
            customer_account_id=account_id,
            checkout_key=idempotency_key,
            checkout_fingerprint=request_fingerprint,
            now=now,
            lead_time_weeks=priced.lead_time_weeks,
        )
        uow.orders.add(order)
        uow.publish(placed)
        # A full address book is no reason to refuse the order; the address is just not kept.
        if (
            buyer is not None
            and request.save_address
            and request.address_id is None
            and len(book) < ADDRESS_BOOK_MAX_SIZE
        ):
            uow.addresses.add(
                CustomerAddress.create(
                    account_id=buyer.account_id, label="", address=address, existing=book, now=now
                )
            )
        cart.clear(now)
        return order

    async def _address(
        self, uow: SalesUnitOfWork, request: CheckoutRequest, buyer: Buyer | None
    ) -> tuple[PostalAddress, list[CustomerAddress]]:
        book = await uow.addresses.book(buyer.account_id) if buyer is not None else []
        if request.address_id is not None:
            entry = next((a for a in book if a.id == request.address_id), None)
            if entry is None:
                raise AddressNotFoundError
            return entry.address, book
        if request.address is None:
            raise InvalidFieldError("address", "required", "an address or address_id is needed")
        return request.address.to_address(), book

    async def _replay_checkout(
        self, uow: SalesUnitOfWork, key: UUID, request_fingerprint: str
    ) -> CheckoutResult | None:
        order = await uow.orders.get_by_checkout_key(key)
        if order is None:
            return None
        if order.checkout_fingerprint != request_fingerprint:
            raise IdempotencyKeyReusedError
        return CheckoutResult(details=await order_details(uow, order), replayed=True)

    async def _replay_payment(
        self, uow: SalesUnitOfWork, order: Order, key: UUID, request_fingerprint: str
    ) -> CheckoutResult | None:
        payment = order.payment_with_key(key)
        if payment is None:
            return None
        if payment.request_fingerprint != request_fingerprint:
            raise IdempotencyKeyReusedError
        return CheckoutResult(details=await order_details(uow, order), replayed=True)


def _guest_email(email: str | None) -> str:
    if email is None or not email.strip():
        raise InvalidFieldError("email", "required", "guests need an e-mail address")
    return normalize_email(email)
