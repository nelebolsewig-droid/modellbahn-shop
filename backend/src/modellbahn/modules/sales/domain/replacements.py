"""Replacement parcels for a shipped order (ADR 0061).

The parcel arrived damaged or never arrived: the shop sends the same pieces once more, free
of charge. The staff book a new label for the shipped order with the reason; the label is
kept with the order as its note (*Vermerk*), and the stock gives the pieces once more
(``ReplacementShipped``). The order's own label, invoice and status stay as they are.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Final
from uuid import UUID

from modellbahn.modules.sales.domain.errors import InvalidFieldError, InvalidOrderStateError
from modellbahn.modules.sales.domain.events import ReplacementShipped
from modellbahn.modules.sales.domain.labels import ShippingProduct, check_weight
from modellbahn.modules.sales.domain.model import Order, OrderStatus
from modellbahn.platform.ids import new_id

REPLACEMENT_NOTE_MAX_LENGTH: Final = 500


class ReplacementReason(StrEnum):
    TRANSPORT_DAMAGE = "transport_damage"
    """Broken on the way (*Transportschaden*)."""
    LOST = "lost"
    """Never arrived (*Paket verloren*)."""
    WRONG_ITEM = "wrong_item"
    """Something else was in the parcel (*Falsch geliefert*)."""
    OTHER = "other"


REASON_NAMES: Final = {
    ReplacementReason.TRANSPORT_DAMAGE: "Transportschaden",
    ReplacementReason.LOST: "Paket verloren",
    ReplacementReason.WRONG_ITEM: "Falsch geliefert",
    ReplacementReason.OTHER: "Sonstiges",
}


def check_replaceable(order: Order) -> None:
    """Only a parcel that left can be sent once more."""
    if order.status is not OrderStatus.SHIPPED:
        msg = f"an order that is {order.status} gets no replacement parcel"
        raise InvalidOrderStateError(msg)


@dataclass(eq=False)
class ReplacementLabel:
    """The label of a replacement parcel; ``document`` is the PDF to print."""

    id: UUID
    order_id: UUID
    reason: ReplacementReason
    note: str
    from_stock: bool
    """The pieces leave the stock (booked out as damaged by the worker)."""
    carrier: str
    product: ShippingProduct
    shipment_number: str
    weight_g: int
    print_format: str
    document: bytes
    created_at: datetime

    @classmethod
    def book(
        cls,
        *,
        order: Order,
        reason: ReplacementReason,
        note: str,
        from_stock: bool,
        carrier: str,
        product: ShippingProduct,
        shipment_number: str,
        weight_g: int,
        print_format: str,
        document: bytes,
        now: datetime,
    ) -> tuple["ReplacementLabel", ReplacementShipped]:
        check_replaceable(order)
        if not shipment_number.strip() or not document:
            msg = "a label needs the carrier's shipment number and its document"
            raise InvalidOrderStateError(msg)
        label = cls(
            id=new_id(),
            order_id=order.id,
            reason=reason,
            note=check_note(note),
            from_stock=from_stock,
            carrier=carrier,
            product=product,
            shipment_number=shipment_number.strip(),
            weight_g=check_weight(weight_g),
            print_format=print_format,
            document=document,
            created_at=now,
        )
        event = ReplacementShipped(
            aggregate_id=order.id,
            occurred_at=now,
            number=order.number,
            total_cents=order.total_cents,
            label_id=label.id,
            shipment_number=label.shipment_number,
            from_stock=from_stock,
        )
        return label, event

    @property
    def reason_name(self) -> str:
        return REASON_NAMES[self.reason]


def check_note(note: str) -> str:
    cleaned = " ".join(note.split())
    if len(cleaned) > REPLACEMENT_NOTE_MAX_LENGTH:
        raise InvalidFieldError(
            "note", "too_long", f"at most {REPLACEMENT_NOTE_MAX_LENGTH} characters"
        )
    return cleaned
