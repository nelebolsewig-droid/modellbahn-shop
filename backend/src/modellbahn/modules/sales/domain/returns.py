"""Return labels for customers who send a parcel back (ADR 0057).

The staff book a return label for a shipped order; the carrier answers with its shipment
number, the label as a PDF and a QR code for the post office counter. Both go to the
customer by e-mail: whoever has no printer shows the QR code. Return labels are kept for
the record; an order may get several (e.g. a second parcel).
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from modellbahn.modules.sales.domain.errors import InvalidOrderStateError
from modellbahn.modules.sales.domain.events import ReturnLabelBooked
from modellbahn.modules.sales.domain.labels import check_weight
from modellbahn.modules.sales.domain.model import Order, OrderStatus
from modellbahn.platform.ids import new_id


def check_returnable(order: Order) -> None:
    """Only what was sent can come back."""
    if order.status is not OrderStatus.SHIPPED:
        msg = f"an order that is {order.status} gets no return label"
        raise InvalidOrderStateError(msg)


@dataclass(eq=False)
class ReturnLabel:
    """A return label the carrier booked; ``document`` is the PDF, ``qr_code`` a PNG."""

    id: UUID
    order_id: UUID
    carrier: str
    shipment_number: str
    weight_g: int
    document: bytes
    qr_code: bytes | None
    created_at: datetime

    @classmethod
    def book(
        cls,
        *,
        order: Order,
        carrier: str,
        shipment_number: str,
        weight_g: int,
        document: bytes,
        qr_code: bytes | None,
        now: datetime,
    ) -> tuple["ReturnLabel", ReturnLabelBooked]:
        check_returnable(order)
        if not shipment_number.strip() or not document:
            msg = "a return label needs the carrier's shipment number and its document"
            raise InvalidOrderStateError(msg)
        label = cls(
            id=new_id(),
            order_id=order.id,
            carrier=carrier,
            shipment_number=shipment_number.strip(),
            weight_g=check_weight(weight_g),
            document=document,
            qr_code=qr_code or None,
            created_at=now,
        )
        event = ReturnLabelBooked(
            aggregate_id=order.id,
            occurred_at=now,
            number=order.number,
            total_cents=order.total_cents,
            label_id=label.id,
        )
        return label, event

    @property
    def filename(self) -> str:
        return f"Ruecksendeschein-{self.shipment_number}.pdf"
