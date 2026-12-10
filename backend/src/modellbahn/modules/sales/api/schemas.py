"""Request and response bodies of the sales API (snake_case JSON).

Amounts are cents (gross, including 19 % VAT).
"""

from datetime import date, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from modellbahn.modules.inventory.contracts.availability import Availability
from modellbahn.modules.media.contracts.images import ImageView, RenditionFormat
from modellbahn.modules.sales.application.cart import CartItem, CartView
from modellbahn.modules.sales.application.checkout import AddressInput
from modellbahn.modules.sales.application.common import OrderDetails, OrderPage
from modellbahn.modules.sales.application.ports import ReportChannel, SoldKind, SoldLine
from modellbahn.modules.sales.application.report import SalesReport
from modellbahn.modules.sales.application.withdrawals import WithdrawalState, WithdrawalView
from modellbahn.modules.sales.domain.invoices import Invoice, InvoiceKind
from modellbahn.modules.sales.domain.kiosks import FairWish
from modellbahn.modules.sales.domain.labels import (
    LABEL_WEIGHT_MAX_G,
    LABEL_WEIGHT_MIN_G,
    ShippingLabel,
    ShippingProduct,
)
from modellbahn.modules.sales.domain.model import (
    CANCEL_NOTE_MAX_LENGTH,
    CARRIER_MAX_LENGTH,
    CART_MAX_LINES,
    EMAIL_MAX_LENGTH,
    LINE_MAX_QUANTITY,
    REPAY_HOLDER_MAX_LENGTH,
    SHIPPING_ZONES,
    TRACKING_NUMBER_MAX_LENGTH,
    CancelReason,
    CustomerAddress,
    Order,
    OrderLine,
    OrderStatus,
    Payment,
    PaymentStatus,
    PostalAddress,
    SalesChannel,
    ShippingZone,
)
from modellbahn.modules.sales.domain.replacements import (
    REPLACEMENT_NOTE_MAX_LENGTH,
    ReplacementLabel,
    ReplacementReason,
)
from modellbahn.modules.sales.domain.returns import ReturnLabel
from modellbahn.modules.sales.domain.withdrawals import (
    ORDER_REFERENCE_MAX_LENGTH,
    WITHDRAWAL_NAME_MAX_LENGTH,
    WITHDRAWAL_SCOPE_MAX_LENGTH,
    Withdrawal,
)
from modellbahn.platform.bank import BankAccount
from modellbahn.platform.config import PaymentProvider

Cents = Annotated[int, Field(ge=0, examples=[8480])]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Shared ---------------------------------------------------------------------------


class LineImageRenditionOut(BaseModel):
    name: str = Field(examples=["thumb"])
    format: RenditionFormat
    width: int
    height: int
    url: str


class LineImageOut(BaseModel):
    """The photo of a cart or order line: placeholder, dominant colour, rendered sizes."""

    asset_id: UUID
    width: int
    height: int
    dominant_color: str = Field(examples=["#c8c8be"])
    lqip: str
    renditions: list[LineImageRenditionOut]

    @classmethod
    def from_view(cls, view: ImageView | None) -> Self | None:
        if view is None or view.width is None or view.height is None or view.lqip is None:
            return None
        return cls(
            asset_id=view.asset_id,
            width=view.width,
            height=view.height,
            dominant_color=view.dominant_color or "#ecece8",
            lqip=view.lqip,
            renditions=[
                LineImageRenditionOut(
                    name=r.name, format=r.format, width=r.width, height=r.height, url=r.url
                )
                for r in view.renditions
            ],
        )


class ShippingCountryOut(BaseModel):
    """A country the shop ships to, with its flat rate and the order value that ships free."""

    code: str = Field(examples=["DE"])
    name: str = Field(examples=["Deutschland"])
    rate_cents: Cents
    free_from_cents: Cents | None = Field(description="Null: shipping is never free.")

    @classmethod
    def from_zone(cls, zone: ShippingZone) -> Self:
        return cls(
            code=zone.country_code,
            name=zone.name,
            rate_cents=zone.rate_cents,
            free_from_cents=zone.free_from_cents,
        )


class TotalsOut(BaseModel):
    subtotal_cents: Cents
    shipping_cents: Cents
    total_cents: Cents
    tax_cents: Cents = Field(description="The 19 % VAT contained in the total.")


class AddressIn(_Request):
    recipient: str = Field(max_length=200, examples=["Erika Mustermann"])
    street: str = Field(max_length=200, examples=["Bahnhofstraße 12"])
    postal_code: str = Field(max_length=20, examples=["38707"])
    city: str = Field(max_length=200, examples=["Altenau"])
    country_code: str = Field(max_length=2, examples=["DE"])

    def to_input(self) -> AddressInput:
        return AddressInput(
            recipient=self.recipient,
            street=self.street,
            postal_code=self.postal_code,
            city=self.city,
            country_code=self.country_code,
        )


class AddressOut(BaseModel):
    recipient: str
    street: str
    postal_code: str
    city: str
    country_code: str
    country_name: str = Field(examples=["Deutschland"])

    @classmethod
    def from_address(cls, address: PostalAddress) -> Self:
        return cls(
            recipient=address.recipient,
            street=address.street,
            postal_code=address.postal_code,
            city=address.city,
            country_code=address.country_code,
            country_name=address.zone.name,
        )


# --- Cart -----------------------------------------------------------------------------


class CartLineOut(BaseModel):
    variant_id: UUID
    product_slug: str
    product_name: str
    scale_code: str
    scale_name: str
    finish_code: str
    finish_name: str
    color: str = Field(description="Empty for a kit or a finished model in one colour.")
    sku: str
    quantity: int
    unit_price_cents: Cents
    compare_at_price_cents: Cents | None
    line_total_cents: Cents
    available: bool = Field(
        description="False if the variant is no longer for sale, or not deliverable in "
        "this quantity (not enough in stock and not made to order)."
    )
    availability: Availability = Field(
        description="`in_stock`: ships at once; `made_to_order`: printed for the customer; "
        "`unavailable`: cannot be ordered like this."
    )
    free_units: int = Field(description="Units of the variant on the shelves right now.")
    lead_time_min_weeks: int | None = Field(description="Set for variants made to order.")
    lead_time_max_weeks: int | None
    preorder: bool = Field(
        default=False, description='Beyond the stock a pre-order, "Vorbestellen" (ADR 0041).'
    )
    available_from: date | None = Field(
        default=None, description="Expected shipping day of a pre-order."
    )
    image: LineImageOut | None

    @classmethod
    def from_item(cls, item: CartItem) -> Self:
        variant = item.variant
        lead_time = variant.lead_time_weeks if variant.allow_backorder else None
        return cls(
            variant_id=variant.variant_id,
            product_slug=variant.product_slug,
            product_name=variant.product_name,
            scale_code=variant.scale_code,
            scale_name=variant.scale_name,
            finish_code=variant.finish_code,
            finish_name=variant.shown_finish_name,
            color=variant.color,
            sku=variant.sku,
            quantity=item.quantity,
            unit_price_cents=variant.price_cents,
            compare_at_price_cents=variant.compare_at_price_cents,
            line_total_cents=item.line_total_cents,
            available=item.available,
            availability=item.availability,
            free_units=item.free_units,
            lead_time_min_weeks=lead_time[0] if lead_time else None,
            lead_time_max_weeks=lead_time[1] if lead_time else None,
            preorder=variant.preorder,
            available_from=variant.available_from,
            image=LineImageOut.from_view(item.image),
        )


class CartOut(BaseModel):
    """The cart at today's prices; shipping is that to Germany until an address is known."""

    lines: list[CartLineOut]
    item_count: int = Field(description="Pieces that can be ordered.")
    totals: TotalsOut
    shipping_country: ShippingCountryOut
    ready_for_checkout: bool
    countries: list[ShippingCountryOut] = Field(description="Every country the shop ships to.")

    @classmethod
    def from_view(cls, view: CartView) -> Self:
        totals = view.totals
        return cls(
            lines=[CartLineOut.from_item(item) for item in view.items],
            item_count=view.item_count,
            totals=TotalsOut(
                subtotal_cents=totals.subtotal_cents,
                shipping_cents=totals.shipping_cents,
                total_cents=totals.total_cents,
                tax_cents=totals.tax_cents,
            ),
            shipping_country=ShippingCountryOut.from_zone(view.shipping_zone),
            ready_for_checkout=view.ready_for_checkout,
            countries=[ShippingCountryOut.from_zone(zone) for zone in SHIPPING_ZONES.values()],
        )


class CartLineIn(_Request):
    quantity: int = Field(ge=0, le=LINE_MAX_QUANTITY, description="0 takes the line out.")


# --- Checkout and orders --------------------------------------------------------------


class CheckoutIn(_Request):
    """What the customer confirmed. Guests send ``email`` and ``address``; customers may
    send ``address_id`` from their book instead, or keep a new address (``save_address``)."""

    expected_total_cents: Cents = Field(
        description="The total shown on the review page; a different total refuses the order."
    )
    email: str | None = Field(default=None, max_length=254)
    address: AddressIn | None = None
    address_id: UUID | None = None
    save_address: bool = False


class PaymentIn(_Request):
    method: Literal["succeeds", "declined", "fails", "sumup", "bank_transfer"] = Field(
        description=(
            "``sumup`` sends the customer to SumUp's page (``payment_url``); the test payment "
            "takes the outcome the mock provider simulates. ``getPaymentProvider`` says which. "
            "``bank_transfer`` is payment in advance where offered: the order then carries "
            "``bank_transfer`` with what to transfer, and waits ten days."
        )
    )


class PaymentProviderOut(BaseModel):
    """Who takes the shop's payments (ADR 0019)."""

    provider: PaymentProvider = Field(
        description=(
            "``sumup``: the customer pays on SumUp's page; ``mock``: the test payment, nothing "
            "is charged; ``off``: the shop takes no orders."
        )
    )
    bank_transfer: bool = Field(
        default=False,
        description="Payment in advance by bank transfer is offered as well (ADR 0022).",
    )


class OrderLineOut(BaseModel):
    variant_id: UUID
    product_slug: str
    sku: str
    title: str = Field(examples=["Stellwerk Altenau · H0 · bemalt"])
    scale_code: str
    finish_code: str
    unit_price_cents: Cents
    quantity: int
    line_total_cents: Cents
    image: LineImageOut | None

    @classmethod
    def from_line(cls, line: OrderLine, images: dict[UUID, ImageView]) -> Self:
        image = images.get(line.image_asset_id) if line.image_asset_id else None
        return cls(
            variant_id=line.variant_id,
            product_slug=line.product_slug,
            sku=line.sku,
            title=line.title,
            scale_code=line.scale_code,
            finish_code=line.finish_code,
            unit_price_cents=line.unit_price_cents,
            quantity=line.quantity,
            line_total_cents=line.line_total_cents,
            image=LineImageOut.from_view(image),
        )


class PaymentOut(BaseModel):
    status: PaymentStatus
    amount_cents: Cents
    refunded_cents: Cents = Field(
        description="What went back so far: part of it after a return, all of it when refunded."
    )
    provider: str = Field(examples=["mock"])
    failure_code: str | None = Field(examples=["declined"])
    created_at: datetime

    @classmethod
    def from_payment(cls, payment: Payment) -> Self:
        return cls(
            status=payment.status,
            amount_cents=payment.amount_cents,
            refunded_cents=payment.refunded_cents,
            provider=payment.provider,
            failure_code=payment.failure_code,
            created_at=payment.created_at,
        )


class BankTransferOut(BaseModel):
    """What to transfer for an order paid in advance (ADR 0022)."""

    account_holder: str = Field(examples=["adp-Modelle"])
    iban: str = Field(description="In groups of four.", examples=["DE89 3704 0044 0532 0130 00"])
    bic: str = Field(examples=["COBADEFFXXX"], description="Empty if not configured.")
    bank_name: str = Field(examples=["Sparkasse Mecklenburg-Strelitz"])
    amount_cents: Cents
    reference: str = Field(
        examples=["MB-2026-00042"], description="The order number, as the only reference."
    )
    due_at: datetime = Field(description="Ten days after the order; afterwards it is cancelled.")

    @classmethod
    def of(cls, order: Order, bank: BankAccount | None) -> Self | None:
        """The details while the order waits for a transfer, else None."""
        due = order.payment_due_at
        if bank is None or order.awaited_transfer is None or due is None:
            return None
        return cls(
            account_holder=bank.holder,
            iban=bank.iban_grouped,
            bic=bank.bic,
            bank_name=bank.bank_name,
            amount_cents=order.total_cents,
            reference=order.number,
            due_at=due,
        )


class InvoiceOut(BaseModel):
    """An issued invoice or correction (ADR 0038); its PDF has a download of its own."""

    id: UUID
    kind: InvoiceKind = Field(description="``invoice`` or ``correction`` (Rechnungskorrektur).")
    number: str = Field(examples=["RE-2026-00001"])
    issued_at: datetime
    total_cents: int = Field(description="Gross; negative for a correction.")
    filename: str = Field(examples=["Rechnung-RE-2026-00001.pdf"])

    @classmethod
    def from_invoice(cls, invoice: Invoice) -> Self:
        return cls(
            id=invoice.id,
            kind=invoice.kind,
            number=invoice.number,
            issued_at=invoice.issued_at,
            total_cents=invoice.total_cents,
            filename=invoice.filename,
        )


class OrderOut(BaseModel):
    """An order as its customer sees it. ``public_token`` is the key of its status page."""

    number: str = Field(examples=["MB-2026-00042"])
    public_token: str
    status: OrderStatus
    email: str
    shipping_address: AddressOut
    lines: list[OrderLineOut]
    totals: TotalsOut
    payments: list[PaymentOut]
    placed_at: datetime
    paid_at: datetime | None
    shipped_at: datetime | None
    cancelled_at: datetime | None
    cancel_reason: CancelReason | None
    carrier: str
    tracking_number: str
    payment_due_at: datetime | None = Field(
        description="Until when a pending order can be paid; afterwards it is cancelled."
    )
    payment_url: str | None = Field(
        description=(
            "The provider's page where a payment that was begun is still open "
            "(``syncOrderPayment`` asks the provider how it went)."
        ),
        examples=["https://checkout.sumup.com/pay/c-1a2b3c"],
    )

    bank_transfer: BankTransferOut | None = Field(
        default=None,
        description="What to transfer while the order waits for payment in advance; its "
        "GiroCode is at ``getOrderGirocode``.",
    )
    lead_time_min_weeks: int | None = Field(
        default=None,
        description="Some pieces are made for the customer: the lead time the checkout "
        "showed; the parcel leaves complete. Null: everything ships from the shelves.",
    )
    lead_time_max_weeks: int | None = None
    making_started_at: datetime | None = Field(
        default=None,
        description="When the first plate for one of its pieces went on a printer (ADR 0034).",
    )
    finishing_started_at: datetime | None = Field(
        default=None,
        description="When the pieces went into painting and assembly (ADR 0046).",
    )
    invoices: list[InvoiceOut] = Field(
        description="Invoice and corrections, issued from dispatch on (ADR 0038).",
    )

    @classmethod
    def from_details(cls, details: OrderDetails, *, bank: BankAccount | None = None) -> Self:
        order = details.order
        return cls(
            number=order.number,
            public_token=order.public_token,
            status=order.status,
            email=order.email,
            shipping_address=AddressOut.from_address(order.shipping_address),
            lines=[OrderLineOut.from_line(line, details.images) for line in order.lines],
            totals=_totals(order),
            payments=[PaymentOut.from_payment(p) for p in order.payments],
            placed_at=order.placed_at,
            paid_at=order.paid_at,
            shipped_at=order.shipped_at,
            cancelled_at=order.cancelled_at,
            cancel_reason=order.cancel_reason,
            carrier=order.carrier,
            tracking_number=order.tracking_number,
            payment_due_at=order.payment_due_at,
            payment_url=pending.checkout_url if (pending := order.pending_payment) else None,
            bank_transfer=BankTransferOut.of(order, bank),
            lead_time_min_weeks=order.lead_time_min_weeks,
            lead_time_max_weeks=order.lead_time_max_weeks,
            making_started_at=order.making_started_at,
            finishing_started_at=order.finishing_started_at,
            invoices=[InvoiceOut.from_invoice(invoice) for invoice in details.invoices],
        )


def _totals(order: Order) -> TotalsOut:
    return TotalsOut(
        subtotal_cents=order.subtotal_cents,
        shipping_cents=order.shipping_cents,
        total_cents=order.total_cents,
        tax_cents=order.tax_cents,
    )


class OrderSummaryOut(BaseModel):
    """An order in a list."""

    id: UUID
    number: str
    status: OrderStatus
    channel: SalesChannel = Field(description="Where it was ordered: the shop or eBay.")
    placed_at: datetime
    item_count: int
    total_cents: Cents
    first_line_title: str
    recipient: str
    guest: bool = Field(description="Placed without an account (and not adopted yet).")
    refunded: bool = Field(
        default=False,
        description="All the money went back, e.g. after a withdrawal: no longer on its way.",
    )
    taken_at_fair: bool = Field(
        default=False, description="Placed by the customer on the fair's iPad (ADR 0058)."
    )
    taken_via: Literal["phone", "whatsapp"] | None = Field(
        default=None, description="Taken by the staff on the phone or from WhatsApp (ADR 0060)."
    )

    @classmethod
    def from_order(cls, order: Order) -> Self:
        return cls(
            id=order.id,
            number=order.number,
            status=order.status,
            channel=order.channel,
            placed_at=order.placed_at,
            item_count=order.item_count,
            total_cents=order.total_cents,
            first_line_title=order.lines[0].title if order.lines else "",
            recipient=order.shipping_address.recipient,
            guest=order.is_guest_order,
            refunded=order.total_cents > 0 and order.refunded_cents >= order.total_cents,
            taken_at_fair=order.taken_at_fair,
            taken_via=order.taken_via,  # type: ignore[arg-type]
        )


class OrderPageOut(BaseModel):
    items: list[OrderSummaryOut]
    next_cursor: str | None

    @classmethod
    def from_page(cls, page: OrderPage) -> Self:
        return cls(
            items=[OrderSummaryOut.from_order(order) for order in page.items],
            next_cursor=page.next_cursor,
        )


class RepaymentOut(BaseModel):
    """A bank transfer's refund that still has to be transferred back by hand (ADR 0040).

    ``holder`` and ``iban`` are empty until the staff type them in from the bank
    statement; then the GiroCode is at ``getRepaymentGirocode``.
    """

    amount_cents: Cents
    holder: str | None = Field(examples=["Erika Mustermann"])
    iban: str | None = Field(
        description="In groups of four, as people read it.",
        examples=["DE89 3704 0044 0532 0130 00"],
    )
    reference: str = Field(
        description="The transfer's purpose, as the GiroCode carries it.",
        examples=["Erstattung MB-2026-00042"],
    )

    @classmethod
    def from_order(cls, order: Order) -> Self | None:
        payment = order.repayment
        if payment is None:
            return None
        iban = payment.repay_iban
        return cls(
            amount_cents=payment.repayment_due_cents,
            holder=payment.repay_holder,
            iban=" ".join(iban[i : i + 4] for i in range(0, len(iban), 4)) if iban else None,
            reference=repayment_reference(order),
        )


def repayment_reference(order: Order) -> str:
    return f"Erstattung {order.number}"


class RepaymentAccountIn(_Request):
    holder: str = Field(
        min_length=1,
        max_length=REPAY_HOLDER_MAX_LENGTH,
        description="The account holder, as the bank statement names the sender.",
    )
    iban: str = Field(min_length=15, max_length=50, examples=["DE89 3704 0044 0532 0130 00"])


class RepaymentSummaryOut(BaseModel):
    """An open repayment in the Stellwerk's list."""

    order_id: UUID
    number: str
    recipient: str
    amount_cents: Cents
    has_account: bool = Field(description="The IBAN is in: the GiroCode can be shown.")

    @classmethod
    def from_order(cls, order: Order) -> Self:
        payment = order.repayment
        return cls(
            order_id=order.id,
            number=order.number,
            recipient=order.shipping_address.recipient,
            amount_cents=payment.repayment_due_cents if payment else 0,
            has_account=payment is not None and payment.repay_iban is not None,
        )


class RepaymentListOut(BaseModel):
    items: list[RepaymentSummaryOut]


class AdminOrderOut(OrderOut):
    """An order in the admin area: also who ordered, where, and the cancellation note."""

    id: UUID
    customer_account_id: UUID | None
    cancel_note: str
    channel: SalesChannel
    external_ref: str | None = Field(
        description="The marketplace's order number, e.g. eBay's 12-34567-89012.",
        examples=["12-34567-89012"],
    )
    repayment: RepaymentOut | None = Field(
        description="A refund of a bank transfer that still has to be transferred back."
    )
    payment_reminded_at: datetime | None = Field(
        default=None,
        description="When the customer was last reminded of the bank transfer still to come.",
    )
    taken_at_fair: bool = Field(
        default=False, description="Placed by the customer on the fair's iPad (ADR 0058)."
    )
    taken_via: Literal["phone", "whatsapp"] | None = Field(
        default=None, description="Taken by the staff on the phone or from WhatsApp (ADR 0060)."
    )

    contact_phone: str = Field(
        default="", description="The customer's phone number, for orders taken by hand."
    )

    @classmethod
    def from_details(cls, details: OrderDetails, *, bank: BankAccount | None = None) -> Self:
        # The staff see the transfer's state in the payments; the account is for customers.
        base = OrderOut.from_details(details, bank=bank).model_dump()
        order = details.order
        return cls(
            **base,
            id=order.id,
            customer_account_id=order.customer_account_id,
            cancel_note=order.cancel_note,
            channel=order.channel,
            external_ref=order.external_ref,
            repayment=RepaymentOut.from_order(order),
            payment_reminded_at=order.payment_reminded_at,
            taken_at_fair=order.taken_at_fair,
            taken_via=order.taken_via,  # type: ignore[arg-type]
            contact_phone=order.contact_phone,
        )


class ShipIn(_Request):
    carrier: str = Field(default="", max_length=CARRIER_MAX_LENGTH, examples=["DHL"])
    tracking_number: str = Field(default="", max_length=TRACKING_NUMBER_MAX_LENGTH)


class CancelIn(_Request):
    note: str = Field(default="", max_length=CANCEL_NOTE_MAX_LENGTH)
    refunded_by_hand: bool = Field(
        default=False,
        description="The money went back in the payment provider's account already; "
        "the shop records the refund without asking the provider again.",
    )


# --- Address book ---------------------------------------------------------------------


class CustomerAddressOut(AddressOut):
    id: UUID
    label: str = Field(examples=["Zuhause"])
    is_default: bool

    @classmethod
    def from_entry(cls, entry: CustomerAddress) -> Self:
        return cls(
            **AddressOut.from_address(entry.address).model_dump(),
            id=entry.id,
            label=entry.label,
            is_default=entry.is_default,
        )


class CustomerAddressIn(AddressIn):
    label: str = Field(default="", max_length=100)
    is_default: bool = False


class CustomerAddressPatchIn(_Request):
    """Only the fields sent are changed; ``is_default: true`` makes the entry the default."""

    label: str | None = Field(default=None, max_length=100)
    address: AddressIn | None = None
    is_default: bool = False


# --- Withdrawals (§ 356a BGB) ----------------------------------------------------------


class WithdrawalIn(_Request):
    """What the withdrawal function asks for: who, which contract, where to confirm."""

    name: str = Field(min_length=1, max_length=WITHDRAWAL_NAME_MAX_LENGTH)
    order_number: str = Field(
        min_length=1, max_length=ORDER_REFERENCE_MAX_LENGTH, examples=["MB-2026-00042"]
    )
    email: str = Field(
        min_length=3,
        max_length=EMAIL_MAX_LENGTH,
        description="The address the confirmation of receipt goes to.",
    )
    scope: str = Field(
        default="",
        max_length=WITHDRAWAL_SCOPE_MAX_LENGTH,
        description="Only some of the articles: which ones. Empty withdraws the whole order.",
    )


class WithdrawalReceiptOut(BaseModel):
    """What came in and when; the same goes out by e-mail as the confirmation of receipt."""

    received_at: datetime
    name: str
    order_number: str
    email: str
    scope: str

    @classmethod
    def from_withdrawal(cls, withdrawal: Withdrawal) -> Self:
        return cls(
            received_at=withdrawal.received_at,
            name=withdrawal.name,
            order_number=withdrawal.order_reference,
            email=withdrawal.email,
            scope=withdrawal.scope,
        )


class WithdrawalOut(WithdrawalReceiptOut):
    """A declaration in the admin area, with where it stands (ADR 0020).

    ``order_id`` is set when it fits an order. ``refund_due_at`` is 14 days after its
    receipt, the latest day for the money to go back.
    """

    id: UUID
    order_id: UUID | None
    state: WithdrawalState
    order_status: OrderStatus | None
    refunded_cents: Cents
    refund_due_at: datetime

    @classmethod
    def from_view(cls, view: WithdrawalView) -> Self:
        withdrawal = view.withdrawal
        return cls(
            id=withdrawal.id,
            received_at=withdrawal.received_at,
            name=withdrawal.name,
            order_number=withdrawal.order_reference,
            email=withdrawal.email,
            scope=withdrawal.scope,
            order_id=withdrawal.order_id,
            state=view.state,
            order_status=view.order_status,
            refunded_cents=view.refunded_cents,
            refund_due_at=view.refund_due_at,
        )


class RefundIn(_Request):
    """What goes back after a return: all that is left, or the articles that came back."""

    amount_cents: int = Field(gt=0, description="At most what is left of the payment.")
    refunded_by_hand: bool = Field(
        default=False,
        description="Refunded in the payment provider's account already; only recorded here.",
    )


class WithdrawalListOut(BaseModel):
    items: list[WithdrawalOut]


class ShippingSetupOut(BaseModel):
    """Whether the Stellwerk books labels, with which carrier and default weight (ADR 0023)."""

    books_labels: bool = Field(
        description="False without a carrier (or without the shop's own address in the "
        "imprint): the staff type the shipment number in."
    )
    carrier: str = Field(examples=["DHL"])
    default_weight_g: int = Field(examples=[1000])
    issues_invoices: bool = Field(
        description="The shop writes invoices when orders ship (ADR 0038). False while the "
        "imprint or a tax number (MB_IMPRINT_VAT_ID or MB_IMPRINT_TAX_NUMBER) is missing.",
    )
    books_returns: bool = Field(
        default=False,
        description="The Stellwerk books return labels for shipped orders (ADR 0057). False "
        "until DHL Retoure is in the contract and MB_DHL_RETURN_RECEIVER_ID is set.",
    )


class LabelIn(_Request):
    weight_g: int | None = Field(
        default=None,
        ge=LABEL_WEIGHT_MIN_G,
        le=LABEL_WEIGHT_MAX_G,
        description="Of the packed parcel; the configured default if left out.",
    )
    ship: bool = Field(
        default=False,
        description="Ship the order in the same go, with the label's number for the "
        "customer's e-mail; refused (`order_pieces_missing`) before the carrier is asked.",
    )


class ShippingLabelOut(BaseModel):
    carrier: str = Field(examples=["DHL"])
    product: ShippingProduct
    shipment_number: str = Field(examples=["00340434161094042557"])
    weight_g: int
    print_format: str = Field(examples=["910-300-400"])
    created_at: datetime

    @classmethod
    def from_label(cls, label: ShippingLabel) -> Self:
        return cls(
            carrier=label.carrier,
            product=label.product,
            shipment_number=label.shipment_number,
            weight_g=label.weight_g,
            print_format=label.print_format,
            created_at=label.created_at,
        )


class ReturnLabelIn(_Request):
    weight_g: int | None = Field(
        default=None,
        ge=LABEL_WEIGHT_MIN_G,
        le=LABEL_WEIGHT_MAX_G,
        description="Of the parcel coming back; the configured default if left out.",
    )


class ReturnLabelOut(BaseModel):
    id: UUID
    carrier: str = Field(examples=["DHL"])
    shipment_number: str = Field(examples=["999990062340"])
    weight_g: int
    has_qr_code: bool
    created_at: datetime

    @classmethod
    def from_label(cls, label: ReturnLabel) -> Self:
        return cls(
            id=label.id,
            carrier=label.carrier,
            shipment_number=label.shipment_number,
            weight_g=label.weight_g,
            has_qr_code=label.qr_code is not None,
            created_at=label.created_at,
        )


class ReturnLabelListOut(BaseModel):
    items: list[ReturnLabelOut]


class ReplacementIn(_Request):
    reason: ReplacementReason = ReplacementReason.TRANSPORT_DAMAGE
    note: str = Field(default="", max_length=REPLACEMENT_NOTE_MAX_LENGTH)
    weight_g: int | None = Field(
        default=None,
        ge=LABEL_WEIGHT_MIN_G,
        le=LABEL_WEIGHT_MAX_G,
        description="Of the replacement parcel; the configured default if left out.",
    )
    from_stock: bool = Field(
        default=True,
        description="Book the order's pieces out of the stock once more (as damaged).",
    )


class ReplacementOut(BaseModel):
    id: UUID
    reason: ReplacementReason
    note: str
    from_stock: bool
    carrier: str = Field(examples=["DHL"])
    product: ShippingProduct
    shipment_number: str = Field(examples=["00340434161094042557"])
    weight_g: int
    created_at: datetime

    @classmethod
    def from_label(cls, label: ReplacementLabel) -> Self:
        return cls(
            id=label.id,
            reason=label.reason,
            note=label.note,
            from_stock=label.from_stock,
            carrier=label.carrier,
            product=label.product,
            shipment_number=label.shipment_number,
            weight_g=label.weight_g,
            created_at=label.created_at,
        )


class ReplacementListOut(BaseModel):
    items: list[ReplacementOut]


# --- Sales report (ADR 0039) ----------------------------------------------------------


class SoldLineOut(BaseModel):
    kind: SoldKind
    key: str = Field(description="The order line's id, or the piece's code.")
    channel: ReportChannel
    sold_at: datetime = Field(description="Paid (orders) or booked out as sold (pieces).")
    title: str
    sku: str
    quantity: int
    unit_price_cents: int
    total_cents: int
    price_from_shop: bool = Field(
        description="No price was entered for the piece: today's shop price stands in."
    )
    order_id: UUID | None
    order_number: str | None
    unit_code: str | None = Field(description="The piece's code; its sale can be corrected.")
    note: str
    staff_name: str | None = Field(description="Who booked the piece out.")
    variant_id: UUID | None
    product_name: str = Field(description="The model, for the evaluation by model.")
    product_slug: str
    scale_code: str = Field(examples=["H0"])
    variant_name: str = Field(examples=["H0 · Fertigmodell, Gelb"])

    @classmethod
    def from_line(cls, line: SoldLine) -> Self:
        return cls(
            kind=line.kind,
            key=line.key,
            channel=line.channel,
            sold_at=line.sold_at,
            title=line.title,
            sku=line.sku,
            quantity=line.quantity,
            unit_price_cents=line.unit_price_cents,
            total_cents=line.total_cents,
            price_from_shop=line.price_from_shop,
            order_id=line.order_id,
            order_number=line.order_number,
            unit_code=line.unit_code,
            note=line.note,
            staff_name=line.staff_name,
            variant_id=line.variant_id,
            product_name=line.product_name,
            product_slug=line.product_slug,
            scale_code=line.scale_code,
            variant_name=line.variant_name,
        )


class SalesReportOut(BaseModel):
    start: date
    end: date = Field(description="Inclusive.")
    lines: list[SoldLineOut] = Field(description="The latest first.")

    @classmethod
    def from_report(cls, report: SalesReport) -> Self:
        return cls(
            start=report.start,
            end=report.end,
            lines=[SoldLineOut.from_line(line) for line in report.lines],
        )


# --- The fair's iPad (ADR 0058) ---------------------------------------------------------


class KioskLineIn(_Request):
    variant_id: UUID
    quantity: int = Field(ge=1, le=LINE_MAX_QUANTITY)


class KioskQuoteIn(_Request):
    """What the customer picked so far, and where it goes (for the shipping)."""

    lines: list[KioskLineIn] = Field(max_length=CART_MAX_LINES)
    country_code: str = Field(default="DE", max_length=2, examples=["DE"])


class KioskOrderIn(_Request):
    """The order typed on the fair's iPad."""

    lines: list[KioskLineIn] = Field(min_length=1, max_length=CART_MAX_LINES)
    email: str = Field(max_length=254)
    address: AddressIn
    payment: Literal["stand", "bank_transfer"] = Field(
        description="``stand``: paid at the stand right away (the staff book it); "
        "``bank_transfer``: payment in advance, the bank details come by e-mail."
    )
    expected_total_cents: Cents


class KioskOut(BaseModel):
    """The running kiosk of this device."""

    expires_at: datetime
    bank_transfer: bool = Field(description="Payment in advance can be offered.")
    fair_name: str | None = Field(
        default=None, description="The fair of today or the next one, for the heading."
    )


class KioskOrderOut(BaseModel):
    """What the customer sees after ordering: the number and how to pay."""

    number: str = Field(examples=["MB-2026-00042"])
    email: str
    payment: Literal["stand", "bank_transfer"]
    totals: TotalsOut


class KioskWishIn(_Request):
    """A model the shop does not offer, as the customer describes it."""

    text: str = Field(min_length=1, max_length=2000)
    name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=200)
    phone: str = Field(default="", max_length=200)


class ShopWishIn(KioskWishIn):
    """A Sonderwunsch from the shop's page. ``website`` is a bot trap: people leave it empty."""

    website: str = Field(default="", max_length=200)


class ShopWishOut(BaseModel):
    received: bool


class FairWishOut(BaseModel):
    id: UUID
    source: Literal["fair", "shop", "phone"]
    name: str
    email: str
    phone: str
    text: str
    created_at: datetime
    done_at: datetime | None

    @classmethod
    def from_wish(cls, wish: FairWish) -> Self:
        return cls(
            id=wish.id,
            source=wish.source,
            name=wish.name,
            email=wish.email,
            phone=wish.phone,
            text=wish.text,
            created_at=wish.created_at,
            done_at=wish.done_at,
        )


class FairWishListOut(BaseModel):
    items: list[FairWishOut]


# --- Orders taken on the phone or from WhatsApp (ADR 0060) ---------------------------


class PhoneOrderIn(_Request):
    """The order the staff typed while on the phone or reading a WhatsApp chat."""

    via: Literal["phone", "whatsapp"]
    lines: list[KioskLineIn] = Field(min_length=1, max_length=CART_MAX_LINES)
    email: str = Field(max_length=254)
    phone: str = Field(default="", max_length=40)
    address: AddressIn
    payment: Literal["bank_transfer", "link"] = Field(
        description="``bank_transfer``: payment in advance, the bank details come by e-mail; "
        "``link``: the customer pays online through the link in the confirmation (24 hours)."
    )
    expected_total_cents: Cents


class PhoneOrderOptionsOut(BaseModel):
    bank_transfer: bool = Field(description="Payment in advance can be offered.")
    pay_by_link: bool = Field(description="A payment provider is set up for online payment.")


class PhoneOrderOut(BaseModel):
    id: UUID
    number: str = Field(examples=["MB-2026-00042"])
    email: str
    payment: Literal["bank_transfer", "link"]
    totals: TotalsOut
