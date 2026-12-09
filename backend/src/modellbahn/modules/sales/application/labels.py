"""Shipping labels from the Stellwerk (ADR 0023): book, print, cancel.

The staff book the label once the parcel is packed; the carrier answers with its shipment
number and the PDF. Dispatching the order then takes that number by itself, so it reaches
the customer's e-mail. A label booked by mistake is cancelled at the carrier; cancelling
the order cancels its label too (from the worker, so that a carrier hiccup is retried).
"""

from uuid import UUID

import structlog

from modellbahn.modules.sales.application.common import UnitOfWorkFactory
from modellbahn.modules.sales.application.orders import check_shippable
from modellbahn.modules.sales.application.ports import Carrier, LabelRequest, SalesUnitOfWork
from modellbahn.modules.sales.domain.errors import (
    CarrierRejectedError,
    CarrierUnavailableError,
    InvalidOrderStateError,
    LabelExistsError,
    LabelNotFoundError,
    OrderNotFoundError,
)
from modellbahn.modules.sales.domain.events import OrderCancelled
from modellbahn.modules.sales.domain.labels import (
    LabelAddress,
    ShippingLabel,
    check_labelable,
    check_weight,
    product_for,
)
from modellbahn.modules.sales.domain.model import Order, OrderStatus
from modellbahn.modules.sales.domain.replacements import (
    ReplacementLabel,
    ReplacementReason,
    check_replaceable,
)
from modellbahn.platform.clock import Clock
from modellbahn.platform.outbox import HandlerRegistry

_logger = structlog.get_logger(__name__)


class ShippingLabelService:
    def __init__(
        self,
        *,
        uow_factory: UnitOfWorkFactory,
        clock: Clock,
        carrier: Carrier,
        shipper: LabelAddress | None,
        default_weight_g: int,
    ) -> None:
        self._uow = uow_factory
        self._clock = clock
        self._carrier = carrier
        self._shipper = shipper
        self._default_weight_g = default_weight_g

    @property
    def carrier_name(self) -> str:
        return self._carrier.name

    @property
    def books_labels(self) -> bool:
        """A carrier is connected and the shop knows its own address (the imprint)."""
        return self._carrier.books_labels and self._shipper is not None

    @property
    def default_weight_g(self) -> int:
        return self._default_weight_g

    async def book(
        self, order_id: UUID, *, weight_g: int | None = None, ship: bool = False
    ) -> ShippingLabel:
        """Book the label of a paid order; one in force per order.

        With ``ship`` the order is shipped in the same go, with the label's shipment
        number for the customer's e-mail (ADR 0028). Everything that can refuse is checked
        before the carrier is asked: pieces still waiting for the workshop, a label in
        force, the weight. Should anything fail once the label is booked, it is cancelled
        at the carrier again, so no paid label is left without an order.
        """
        if self._shipper is None or not self._carrier.books_labels:
            raise CarrierUnavailableError
        async with self._uow() as uow:
            order = await _locked(uow, order_id)
            check_labelable(order)
            if await uow.labels.active_for(order.id) is not None:
                raise LabelExistsError
            if ship:
                await check_shippable(uow, order)
            weight = check_weight(weight_g if weight_g is not None else self._default_weight_g)
            product = product_for(order.shipping_address.country_code)
            booked = await self._carrier.book(
                LabelRequest(
                    reference=order.number,
                    product=product,
                    shipper=self._shipper,
                    consignee=LabelAddress.of(order.shipping_address),
                    weight_g=weight,
                )
            )
            try:
                label = ShippingLabel.book(
                    order=order,
                    carrier=self._carrier.name,
                    product=product,
                    shipment_number=booked.shipment_number,
                    weight_g=weight,
                    print_format=booked.print_format,
                    document=booked.document,
                    now=self._clock.now(),
                )
                uow.labels.add(label)
                if ship:
                    # Checked above, with the order locked: no second look at the stock.
                    uow.publish(
                        order.ship(
                            carrier=label.carrier,
                            tracking_number=label.shipment_number,
                            now=self._clock.now(),
                        )
                    )
                await uow.commit()
            except BaseException:
                await self._drop_unused(booked.shipment_number, order=order.number)
                raise
        _logger.info(
            "sales.label.booked",
            order=order.number,
            shipment=label.shipment_number,
            product=product.value,
        )
        return label

    async def book_replacement(
        self,
        order_id: UUID,
        *,
        reason: ReplacementReason,
        note: str = "",
        weight_g: int | None = None,
        from_stock: bool = True,
    ) -> ReplacementLabel:
        """Book the label of a replacement parcel for a shipped order (ADR 0061).

        Free of charge for the customer: nothing about the order's money, invoice or
        status changes. The label stays with the order as its note; with ``from_stock`` the
        worker books the order's pieces out once more. Several per order are possible.
        """
        if self._shipper is None or not self._carrier.books_labels:
            raise CarrierUnavailableError
        async with self._uow() as uow:
            order = await _locked(uow, order_id)
            check_replaceable(order)
            weight = check_weight(weight_g if weight_g is not None else self._default_weight_g)
            product = product_for(order.shipping_address.country_code)
            booked = await self._carrier.book(
                LabelRequest(
                    reference=order.number,
                    product=product,
                    shipper=self._shipper,
                    consignee=LabelAddress.of(order.shipping_address),
                    weight_g=weight,
                )
            )
            try:
                label, event = ReplacementLabel.book(
                    order=order,
                    reason=reason,
                    note=note,
                    from_stock=from_stock,
                    carrier=self._carrier.name,
                    product=product,
                    shipment_number=booked.shipment_number,
                    weight_g=weight,
                    print_format=booked.print_format,
                    document=booked.document,
                    now=self._clock.now(),
                )
                uow.replacement_labels.add(label)
                uow.publish(event)
                await uow.commit()
            except BaseException:
                await self._drop_unused(booked.shipment_number, order=order.number)
                raise
        _logger.info(
            "sales.replacement.booked",
            order=order.number,
            shipment=label.shipment_number,
            reason=reason.value,
        )
        return label

    async def replacements(self, order_id: UUID) -> list[ReplacementLabel]:
        async with self._uow() as uow:
            return await uow.replacement_labels.for_order(order_id)

    async def replacement(self, order_id: UUID, label_id: UUID) -> ReplacementLabel:
        async with self._uow() as uow:
            label = await uow.replacement_labels.get(label_id)
            if label is None or label.order_id != order_id:
                raise LabelNotFoundError
            return label

    async def _drop_unused(self, shipment_number: str, *, order: str) -> None:
        """Cancel a label the shop could not keep; best effort, the original error wins."""
        try:
            await self._carrier.cancel(shipment_number)
        except Exception as error:
            _logger.error(
                "sales.label.orphaned", order=order, shipment=shipment_number, error=repr(error)
            )
        else:
            _logger.warning("sales.label.dropped_unused", order=order, shipment=shipment_number)

    async def active(self, order_id: UUID) -> ShippingLabel:
        async with self._uow() as uow:
            label = await uow.labels.active_for(order_id)
            if label is None:
                raise LabelNotFoundError
            return label

    async def cancel(self, order_id: UUID) -> None:
        """Drop the order's label at the carrier, e.g. after a wrong weight or address.

        Not once the order is shipped: the parcel is on its way with this label.
        """
        async with self._uow() as uow:
            order = await _locked(uow, order_id)
            if order.status is OrderStatus.SHIPPED:
                msg = "a shipped order keeps its label"
                raise InvalidOrderStateError(msg)
            label = await uow.labels.active_for(order_id, for_update=True)
            if label is None:
                raise LabelNotFoundError
            await self._carrier.cancel(label.shipment_number)
            label.cancel(self._clock.now())
            await uow.commit()
        _logger.info("sales.label.cancelled", shipment=label.shipment_number)

    async def cancel_with_order(self, event: OrderCancelled) -> None:
        """A cancelled order's label goes too; the outbox tries again if the carrier is down."""
        async with self._uow() as uow:
            label = await uow.labels.active_for(event.aggregate_id, for_update=True)
            if label is None:
                return
            try:
                if not self._carrier.books_labels:
                    # DHL was switched off since: the label is dropped here, never used.
                    _logger.warning("sales.label.cancel_skipped", shipment=label.shipment_number)
                else:
                    await self._carrier.cancel(label.shipment_number)
            except CarrierRejectedError as error:
                # The carrier no longer knows it (cancelled there, or never used): it is gone.
                _logger.warning(
                    "sales.label.cancel_refused",
                    shipment=label.shipment_number,
                    reason=error.reason,
                )
            label.cancel(self._clock.now())
            await uow.commit()
        _logger.info("sales.label.cancelled_with_order", order=event.number)

    def register(self, registry: HandlerRegistry) -> None:
        registry.register(OrderCancelled, self.cancel_with_order)


async def _locked(uow: SalesUnitOfWork, order_id: UUID) -> Order:
    order = await uow.orders.get(order_id, for_update=True)
    if order is None:
        raise OrderNotFoundError
    return order
