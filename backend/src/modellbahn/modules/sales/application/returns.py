"""Return labels from the Stellwerk (ADR 0057): book one, the customer gets it by e-mail.

The customer asks to send something back; the staff press "Retourenlabel" at the shipped
order. The carrier books the label from the customer's address to the shop and answers
with a PDF and a QR code; the worker mails both to the customer (``ReturnLabelBooked``).
"""

from uuid import UUID

import structlog

from modellbahn.modules.sales.application.common import UnitOfWorkFactory
from modellbahn.modules.sales.application.ports import ReturnCarrier, ReturnRequest
from modellbahn.modules.sales.domain.errors import (
    CarrierUnavailableError,
    LabelNotFoundError,
    OrderNotFoundError,
)
from modellbahn.modules.sales.domain.labels import LabelAddress, check_weight
from modellbahn.modules.sales.domain.returns import ReturnLabel, check_returnable
from modellbahn.platform.clock import Clock

_logger = structlog.get_logger(__name__)


class ReturnLabelService:
    def __init__(
        self,
        *,
        uow_factory: UnitOfWorkFactory,
        clock: Clock,
        carrier: ReturnCarrier,
        default_weight_g: int,
    ) -> None:
        self._uow = uow_factory
        self._clock = clock
        self._carrier = carrier
        self._default_weight_g = default_weight_g

    @property
    def books_returns(self) -> bool:
        return self._carrier.books_returns

    async def book(self, order_id: UUID, *, weight_g: int | None = None) -> ReturnLabel:
        """Book a return label for a shipped order and send it to the customer."""
        if not self._carrier.books_returns:
            raise CarrierUnavailableError
        async with self._uow() as uow:
            order = await uow.orders.get(order_id, for_update=True)
            if order is None:
                raise OrderNotFoundError
            check_returnable(order)
            weight = check_weight(weight_g if weight_g is not None else self._default_weight_g)
            booked = await self._carrier.book_return(
                ReturnRequest(
                    reference=order.number,
                    shipper=LabelAddress.of(order.shipping_address),
                    weight_g=weight,
                )
            )
            label, event = ReturnLabel.book(
                order=order,
                carrier=self._carrier.name,
                shipment_number=booked.shipment_number,
                weight_g=weight,
                document=booked.document,
                qr_code=booked.qr_code,
                now=self._clock.now(),
            )
            uow.return_labels.add(label)
            uow.publish(event)
            await uow.commit()
        _logger.info(
            "sales.return_label.booked", order=order.number, shipment=label.shipment_number
        )
        return label

    async def for_order(self, order_id: UUID) -> list[ReturnLabel]:
        async with self._uow() as uow:
            return await uow.return_labels.for_order(order_id)

    async def get(self, order_id: UUID, label_id: UUID) -> ReturnLabel:
        async with self._uow() as uow:
            label = await uow.return_labels.get(label_id)
            if label is None or label.order_id != order_id:
                raise LabelNotFoundError
            return label
