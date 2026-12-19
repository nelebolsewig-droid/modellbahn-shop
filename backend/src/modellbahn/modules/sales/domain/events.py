"""Domain events of the sales module.

Every order event (but the internal ``OrderDelayed``) and every withdrawal shows up live in
the admin area. Payloads carry the order number and amounts, never the customer's name,
e-mail or address: handlers load what they need.
"""

from dataclasses import dataclass
from typing import ClassVar, Final
from uuid import UUID

from modellbahn.platform.events import DomainEvent, JsonObject, domain_event

ORDER_AGGREGATE: Final = "sales.order"
STAFF_AUDIENCE: Final = frozenset({"staff"})


@dataclass(frozen=True, kw_only=True)
class _OrderEvent(DomainEvent):
    # The registry wants event_type and aggregate_type on each event class itself.
    audience: ClassVar[frozenset[str]] = STAFF_AUDIENCE

    number: str
    total_cents: int

    def public_payload(self) -> JsonObject:
        return {
            "order_id": str(self.aggregate_id),
            "number": self.number,
            "total_cents": self.total_cents,
        }


@domain_event
@dataclass(frozen=True, kw_only=True)
class OrderPlaced(_OrderEvent):
    """A customer ordered; the payment is still open."""

    event_type: ClassVar[str] = "sales.order.placed"
    aggregate_type: ClassVar[str] = ORDER_AGGREGATE


@domain_event
@dataclass(frozen=True, kw_only=True)
class OrderPaid(_OrderEvent):
    """The payment of an order came in: the order is binding and can be packed."""

    event_type: ClassVar[str] = "sales.order.paid"
    aggregate_type: ClassVar[str] = ORDER_AGGREGATE


@domain_event
@dataclass(frozen=True, kw_only=True)
class OrderDelayed(_OrderEvent):
    """Pieces of a paid order are made for the customer although the checkout saw them on
    the shelves (ADR 0029): the order now knows the lead time, the customer hears so once.

    Not shown live: the backordered pieces already are (``inventory.allocation.backordered``).
    """

    event_type: ClassVar[str] = "sales.order.delayed"
    aggregate_type: ClassVar[str] = ORDER_AGGREGATE
    audience: ClassVar[frozenset[str]] = frozenset()

    lead_time_min_weeks: int
    lead_time_max_weeks: int


@domain_event
@dataclass(frozen=True, kw_only=True)
class OrderFinishingStarted(_OrderEvent):
    """The staff pressed „Lackierung & Montage“ (ADR 0046): the customer hears so once."""

    event_type: ClassVar[str] = "sales.order.finishing_started"
    aggregate_type: ClassVar[str] = ORDER_AGGREGATE


@domain_event
@dataclass(frozen=True, kw_only=True)
class OrderMakingStarted(_OrderEvent):
    """The first plate for a piece of this paid order is on the printer (ADR 0034): the
    customer hears so once, and the order page shows it."""

    event_type: ClassVar[str] = "sales.order.making_started"
    aggregate_type: ClassVar[str] = ORDER_AGGREGATE

    by_hand: bool = False
    """Started by the button „In Fertigung“ at the order desk, not by a printer."""


@domain_event
@dataclass(frozen=True, kw_only=True)
class OrderShipped(_OrderEvent):
    """The parcel left the workshop."""

    event_type: ClassVar[str] = "sales.order.shipped"
    aggregate_type: ClassVar[str] = ORDER_AGGREGATE


@domain_event
@dataclass(frozen=True, kw_only=True)
class OrderCancelled(_OrderEvent):
    """The order was cancelled; a payment that had come in was refunded."""

    event_type: ClassVar[str] = "sales.order.cancelled"
    aggregate_type: ClassVar[str] = ORDER_AGGREGATE

    refunded: bool
    refund_by_transfer: bool = False
    """The money came by bank transfer: the shop transfers it back by hand (ADR 0022)."""
    refund_cents: int = 0
    """What goes back with the cancellation (less than the total after a partial refund)."""
    cancelled_by: str = ""
    """The staff member who pressed „Stornieren“ in the Stellwerk; empty otherwise."""


@domain_event
@dataclass(frozen=True, kw_only=True)
class OrderRefunded(_OrderEvent):
    """Money went back for a paid or shipped order, e.g. after a return (ADR 0020)."""

    event_type: ClassVar[str] = "sales.order.refunded"
    aggregate_type: ClassVar[str] = ORDER_AGGREGATE

    amount_cents: int
    refunded_cents: int
    """Everything refunded for the order so far, this amount included."""
    by_transfer: bool = False
    """The money came by bank transfer: the shop transfers it back by hand (ADR 0022)."""


@domain_event
@dataclass(frozen=True, kw_only=True)
class ReturnLabelBooked(_OrderEvent):
    """A return label was booked for a shipped order; it goes to the customer (ADR 0057)."""

    event_type: ClassVar[str] = "sales.order.return_label_booked"
    aggregate_type: ClassVar[str] = ORDER_AGGREGATE

    label_id: UUID


@domain_event
@dataclass(frozen=True, kw_only=True)
class ReplacementShipped(_OrderEvent):
    """A replacement parcel got its label, e.g. after transport damage (ADR 0061); with
    ``from_stock`` the inventory books the order's pieces out once more."""

    event_type: ClassVar[str] = "sales.order.replacement_shipped"
    aggregate_type: ClassVar[str] = ORDER_AGGREGATE

    label_id: UUID
    shipment_number: str
    from_stock: bool = True


@domain_event
@dataclass(frozen=True, kw_only=True)
class BankTransferChosen(_OrderEvent):
    """The customer will pay in advance by bank transfer; they get the bank details."""

    event_type: ClassVar[str] = "sales.order.bank_transfer_chosen"
    aggregate_type: ClassVar[str] = ORDER_AGGREGATE


@domain_event
@dataclass(frozen=True, kw_only=True)
class PaymentReminderDue(_OrderEvent):
    """The transfer has not come in: the customer gets a friendly reminder."""

    event_type: ClassVar[str] = "sales.order.payment_reminder_due"
    aggregate_type: ClassVar[str] = ORDER_AGGREGATE


WITHDRAWAL_AGGREGATE: Final = "sales.withdrawal"


@domain_event
@dataclass(frozen=True, kw_only=True)
class WithdrawalReceived(DomainEvent):
    """A consumer withdrew from a contract with the shop's withdrawal function (§ 356a BGB).

    The confirmation of receipt goes out with this event; staff see it live. The payload
    names the order only when number and e-mail address fit one, and never the person.
    """

    event_type: ClassVar[str] = "sales.withdrawal.received"
    aggregate_type: ClassVar[str] = WITHDRAWAL_AGGREGATE
    audience: ClassVar[frozenset[str]] = STAFF_AUDIENCE

    order_id: UUID | None
    number: str | None

    def public_payload(self) -> JsonObject:
        return {
            "withdrawal_id": str(self.aggregate_id),
            "order_id": str(self.order_id) if self.order_id is not None else None,
            "number": self.number,
        }


@domain_event
@dataclass(frozen=True, kw_only=True)
class FairWishNoted(DomainEvent):
    """A customer described a model on the fair's iPad (ADR 0058); they get a confirmation.

    No payload: the handler loads the wish, so name and address stay out of the outbox.
    """

    event_type: ClassVar[str] = "sales.fair_wish.noted"
    aggregate_type: ClassVar[str] = "sales.fair_wish"
