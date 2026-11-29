"""Request and response bodies of the inventory API (snake_case JSON)."""

from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from modellbahn.modules.catalog.contracts.variants import SaleVariant
from modellbahn.modules.inventory.application.allocation import PickItem, PickList, PieceState
from modellbahn.modules.inventory.application.assembly import Assembly, AssemblyPlan, PlannedPart
from modellbahn.modules.inventory.application.availability import VariantAvailability
from modellbahn.modules.inventory.application.labels import (
    A4_LABELS_PER_SHEET,
    LABELS_PER_PRINT_MAX,
    VariantLabels,
)
from modellbahn.modules.inventory.application.locations import (
    SHELF_LEVELS_MAX,
    LocationContents,
    LocationNode,
    NewShelf,
)
from modellbahn.modules.inventory.application.parts import (
    PartDetails,
    PartHistoryEntry,
    PartStockLine,
    ReceiptView,
)
from modellbahn.modules.inventory.application.ports import LabelSheet
from modellbahn.modules.inventory.application.scanning import (
    CHANNEL_CONTEXT,
    LOCATION_CONTEXT,
    ORDER_CONTEXT,
    REASON_CONTEXT,
)
from modellbahn.modules.inventory.application.stock import (
    COUNT_LINES_MAX,
    STOCK_QUANTITY_MAX,
    CountLine,
    CountResult,
    HistoryRow,
    MoveResult,
    PlaceStock,
    PlaceTotal,
    ProductStock,
    ScrapResult,
    ToMake,
)
from modellbahn.modules.inventory.application.till import (
    TillItemView,
    TillLineView,
    TillOverview,
)
from modellbahn.modules.inventory.application.units import (
    AssembledPart,
    HistoryEntry,
    StockLine,
    UnitDetails,
    UnitList,
    UnitMove,
    UnitRestore,
    UnitScrap,
    UnitView,
)
from modellbahn.modules.inventory.application.valuation import StockValue, ValueShare
from modellbahn.modules.inventory.domain.availability import Availability
from modellbahn.modules.inventory.domain.codes import format_unit_code
from modellbahn.modules.inventory.domain.model import (
    LOCATION_NAME_MAX_LENGTH,
    SALE_PRICE_MAX_CENTS,
    SCAN_QUANTITY_MAX,
    SCRAP_NOTE_MAX_LENGTH,
    UNITS_PER_BATCH_MAX,
    UNITS_SELECTED_MAX,
    Location,
    LocationKind,
    MovementReason,
    Sale,
    SaleChannel,
    ScanMode,
    ScanOutcome,
    ScrapReason,
    UnitStatus,
)
from modellbahn.modules.inventory.domain.parts import (
    KITS_PER_ASSEMBLY_MAX,
    PART_NOTE_MAX_LENGTH,
    PART_QUANTITY_MAX,
    PartMovementReason,
)
from modellbahn.modules.inventory.domain.scanning import MAX_RAW_LENGTH, CodeKind
from modellbahn.modules.inventory.domain.till import (
    TILL_NAME_MAX_LENGTH,
    TillLineState,
    TillPayment,
)
from modellbahn.modules.manufacturing.contracts.part_numbers import PART_NUMBER_MAX_LENGTH
from modellbahn.modules.manufacturing.contracts.parts import PartInfo, PrintJobInfo, Technology
from modellbahn.modules.sales.contracts.orders import OrderStatus


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Locations ------------------------------------------------------------------------


class LocationOut(BaseModel):
    id: UUID
    code: str = Field(examples=["R02-F04-B12"])
    path: str = Field(examples=["LAGER.R02.F04.B12"])
    kind: LocationKind
    name: str
    parent_id: UUID | None
    holds_goods: bool
    depth: int

    @classmethod
    def from_location(cls, location: Location, *, has_children: bool) -> Self:
        """``holds_goods`` says whether goods may go in now: a shelf with Böden takes none."""
        return cls(
            id=location.id,
            code=location.code,
            path=location.path,
            kind=location.kind,
            name=location.name,
            parent_id=location.parent_id,
            holds_goods=location.takes_goods(has_children=has_children),
            depth=location.depth,
        )

    @classmethod
    def of_place(cls, location: Location) -> Self:
        """A place where goods lie; nothing hangs below a shelf with goods on it."""
        return cls.from_location(location, has_children=False)


class LocationNodeOut(LocationOut):
    unit_count: int = Field(description="Units lying in this location itself.")
    total_count: int = Field(description="Units in this location and everything below it.")
    part_count: int = Field(description="Printed parts lying in this location itself.")
    place: str = Field(
        examples=["Regal 2, Boden 3"], description="How people call it; the code if unnamed."
    )

    @classmethod
    def from_node(cls, node: LocationNode) -> Self:
        location = LocationOut.from_location(node.location, has_children=node.has_children)
        return cls(
            **location.model_dump(),
            unit_count=node.unit_count,
            total_count=node.total_count,
            part_count=node.part_count,
            place=node.place,
        )


class LocationTreeOut(BaseModel):
    items: list[LocationNodeOut] = Field(
        description="Path order: every parent before its children."
    )


class LocationCreateIn(_Request):
    parent_code: str | None = Field(
        default=None, max_length=44, description="Empty for a site.", examples=["R02-F04"]
    )
    segment: str = Field(min_length=1, max_length=8, examples=["B12"])
    kind: LocationKind
    name: str = Field(default="", max_length=LOCATION_NAME_MAX_LENGTH)


class LocationPatchIn(_Request):
    name: str = Field(max_length=LOCATION_NAME_MAX_LENGTH)


# --- Parts ----------------------------------------------------------------------------


class StockPartOut(BaseModel):
    """A printed part as the manufacturing module names it."""

    part_id: UUID
    part_number: str = Field(examples=["STW-ALT-DACH-H0"])
    name: str
    scale_code: str
    technology: Technology
    active: bool

    @classmethod
    def from_part(cls, part: PartInfo) -> Self:
        return cls(
            part_id=part.part_id,
            part_number=part.part_number,
            name=part.name,
            scale_code=part.scale_code,
            technology=part.technology,
            active=part.active,
        )


class PartPlaceOut(BaseModel):
    location_code: str
    location_name: str
    quantity: int


class PartStockLineOut(BaseModel):
    part: StockPartOut
    total: int = Field(description="Parts in boxes and compartments.")
    incoming: int = Field(description="Good parts of finished plates still in receiving.")
    places: list[PartPlaceOut] = Field(description="Where they lie, in walking order.")

    @classmethod
    def from_line(cls, line: PartStockLine) -> Self:
        return cls(
            part=StockPartOut.from_part(line.part),
            total=line.total,
            incoming=line.incoming,
            places=[
                PartPlaceOut(
                    location_code=place.location.code,
                    location_name=place.location.name,
                    quantity=place.quantity,
                )
                for place in line.locations
            ],
        )


class PartStockOut(BaseModel):
    items: list[PartStockLineOut] = Field(description="By part number.")


class PrintJobRefOut(BaseModel):
    job_id: UUID
    number: int = Field(examples=[17])
    printer_code: str = Field(examples=["D04"])
    finished_at: datetime | None

    @classmethod
    def from_job(cls, job: PrintJobInfo) -> Self:
        return cls(
            job_id=job.job_id,
            number=job.number,
            printer_code=job.printer_code,
            finished_at=job.finished_at,
        )


class ReceiptOut(BaseModel):
    """The good parts of one part from one finished plate, on their way into a box."""

    id: UUID
    part: StockPartOut | None
    print_job: PrintJobRefOut | None
    quantity: int
    stored: int
    written_off: int
    open: int = Field(description="Still waiting for a box.")
    created_at: datetime

    @classmethod
    def from_view(cls, view: ReceiptView) -> Self:
        receipt = view.receipt
        return cls(
            id=receipt.id,
            part=StockPartOut.from_part(view.part) if view.part else None,
            print_job=PrintJobRefOut.from_job(view.job) if view.job else None,
            quantity=receipt.quantity,
            stored=receipt.stored,
            written_off=receipt.written_off,
            open=receipt.open,
            created_at=receipt.created_at,
        )


class ReceivingOut(BaseModel):
    items: list[ReceiptOut] = Field(description="Oldest first.")


class PartHistoryEntryOut(BaseModel):
    id: int
    reason: PartMovementReason
    quantity: int
    from_location_code: str | None
    to_location_code: str | None
    print_job_number: int | None
    unit_code: str | None
    note: str
    staff_name: str | None
    scan_id: UUID | None
    reverses_id: int | None
    occurred_at: datetime

    @classmethod
    def from_entry(cls, item: PartHistoryEntry) -> Self:
        entry = item.entry
        if entry.id is None:  # pragma: no cover - entries are read after they were stored
            msg = "journal entry without id"
            raise ValueError(msg)
        return cls(
            id=entry.id,
            reason=entry.reason,
            quantity=entry.quantity,
            from_location_code=item.from_location.code if item.from_location else None,
            to_location_code=item.to_location.code if item.to_location else None,
            print_job_number=item.job_number,
            unit_code=item.unit_code,
            note=entry.note,
            staff_name=item.staff_name,
            scan_id=entry.scan_id,
            reverses_id=entry.reverses_id,
            occurred_at=entry.occurred_at,
        )


class PartDetailsOut(BaseModel):
    stock: PartStockLineOut
    receipts: list[ReceiptOut] = Field(description="Still in receiving, oldest first.")
    history: list[PartHistoryEntryOut] = Field(description="Newest first.")

    @classmethod
    def from_details(cls, details: PartDetails) -> Self:
        return cls(
            stock=PartStockLineOut.from_line(details.line),
            receipts=[ReceiptOut.from_view(view) for view in details.receipts],
            history=[PartHistoryEntryOut.from_entry(item) for item in details.history],
        )


class PartCountIn(_Request):
    location_code: str = Field(min_length=1, max_length=44, examples=["R02-F04-B12"])
    quantity: int = Field(ge=0, le=PART_QUANTITY_MAX, description="What was counted there.")
    note: str = Field(default="", max_length=PART_NOTE_MAX_LENGTH)


class WriteOffIn(_Request):
    note: str = Field(default="", max_length=PART_NOTE_MAX_LENGTH)


# --- Units ----------------------------------------------------------------------------


class VariantRefOut(BaseModel):
    """The variant a unit is a piece of, as the catalogue names it now."""

    variant_id: UUID
    product_id: UUID
    product_slug: str
    title: str = Field(examples=["Stellwerk Altenau · H0 · bemalt"])
    sku: str = Field(examples=["MB-000042-H0-B"])
    gtin: str
    allow_backorder: bool
    price_cents: int = Field(description="Today's gross shop price of one piece.")

    @classmethod
    def from_variant(cls, variant: SaleVariant) -> Self:
        return cls(
            variant_id=variant.variant_id,
            product_id=variant.product_id,
            product_slug=variant.product_slug,
            title=variant.title,
            sku=variant.sku,
            gtin=variant.gtin,
            allow_backorder=variant.allow_backorder,
            price_cents=variant.price_cents,
        )


class UnitOut(BaseModel):
    id: UUID
    code: str = Field(examples=["7KQ2X9F4MZ"])
    display_code: str = Field(examples=["7KQ2 X9F4 MZ"], description="Grouped for reading.")
    status: UnitStatus
    variant_id: UUID
    variant: VariantRefOut | None
    location: LocationOut | None
    order_id: UUID | None
    order_number: str | None
    scrap_note: str
    scrap_reason: ScrapReason | None = Field(
        description="Why it was taken out by hand; empty for older ones."
    )
    sale_channel: SaleChannel | None = Field(
        default=None, description="Where it was sold, if booked out as sold."
    )
    sale_price_cents: int | None = Field(
        default=None, description="What it was sold for; empty while unknown."
    )
    created_at: datetime = Field(description="When it was labelled.")
    updated_at: datetime

    @classmethod
    def from_view(cls, view: UnitView) -> Self:
        unit = view.unit
        return cls(
            id=unit.id,
            code=unit.code,
            display_code=format_unit_code(unit.code),
            status=unit.status,
            variant_id=unit.variant_id,
            variant=VariantRefOut.from_variant(view.variant) if view.variant else None,
            location=LocationOut.of_place(view.location) if view.location else None,
            order_id=view.order_id,
            order_number=view.order_number,
            scrap_note=unit.scrap_note,
            scrap_reason=unit.scrap_reason,
            sale_channel=unit.sale_channel,
            sale_price_cents=unit.sale_price_cents,
            created_at=unit.created_at,
            updated_at=unit.updated_at,
        )


class UnitBatchOut(BaseModel):
    items: list[UnitOut]


class UnitListOut(BaseModel):
    items: list[UnitOut] = Field(description="Oldest first.")
    more: bool = Field(description="True if there are more; the oldest are listed.")

    @classmethod
    def from_list(cls, listed: UnitList) -> Self:
        return cls(items=[UnitOut.from_view(view) for view in listed.views], more=listed.more)


class HistoryEntryOut(BaseModel):
    id: int
    reason: MovementReason
    from_status: UnitStatus | None
    to_status: UnitStatus
    from_location_code: str | None
    to_location_code: str | None
    from_variant: VariantRefOut | None = Field(
        description="Of a correction: the variant the unit was recorded as; else empty."
    )
    to_variant: VariantRefOut | None = Field(
        description="Of a correction: the variant the unit is; else empty."
    )
    order_number: str | None
    staff_name: str | None
    scan_id: UUID | None
    reverses_id: int | None
    occurred_at: datetime

    @classmethod
    def from_entry(cls, item: HistoryEntry) -> Self:
        entry = item.entry
        if entry.id is None:  # pragma: no cover - entries are read after they were stored
            msg = "journal entry without id"
            raise ValueError(msg)
        return cls(
            id=entry.id,
            reason=entry.reason,
            from_status=entry.from_status,
            to_status=entry.to_status,
            from_location_code=item.from_location.code if item.from_location else None,
            to_location_code=item.to_location.code if item.to_location else None,
            from_variant=VariantRefOut.from_variant(item.from_variant)
            if item.from_variant
            else None,
            to_variant=VariantRefOut.from_variant(item.to_variant) if item.to_variant else None,
            order_number=item.order_number,
            staff_name=item.staff_name,
            scan_id=entry.scan_id,
            reverses_id=entry.reverses_id,
            occurred_at=entry.occurred_at,
        )


class AssembledPartOut(BaseModel):
    part: StockPartOut | None
    quantity: int
    location_code: str | None = Field(description="The box the parts were taken from.")

    @classmethod
    def from_part(cls, item: AssembledPart) -> Self:
        return cls(
            part=StockPartOut.from_part(item.part) if item.part else None,
            quantity=item.quantity,
            location_code=item.location.code if item.location else None,
        )


class UnitDetailsOut(UnitOut):
    history: list[HistoryEntryOut] = Field(description="Oldest first.")
    parts: list[AssembledPartOut] = Field(
        description="What the unit was assembled from; empty for a unit labelled by hand."
    )

    @classmethod
    def from_details(cls, details: UnitDetails) -> Self:
        return cls(
            **UnitOut.from_view(details.view).model_dump(),
            history=[HistoryEntryOut.from_entry(item) for item in details.history],
            parts=[AssembledPartOut.from_part(item) for item in details.parts],
        )


class UnitsCreateIn(_Request):
    variant_id: UUID
    quantity: int = Field(ge=1, le=UNITS_PER_BATCH_MAX)
    location_code: str = Field(
        min_length=1,
        max_length=44,
        examples=["R01-F02"],
        description="Where the pieces lie: they are booked in there at once (Einbuchen).",
    )


class SaleIn(_Request):
    """Where a piece booked out as sold went and what it brought in (ADR 0039)."""

    channel: SaleChannel | None = Field(
        default=None, description="Messe, Laden, privat, sonstiges; empty if unknown."
    )
    price_cents: int | None = Field(
        default=None,
        ge=0,
        le=SALE_PRICE_MAX_CENTS,
        description="Gross price of one piece; empty: the report counts the shop price.",
    )

    def sale(self) -> Sale:
        return Sale(channel=self.channel, price_cents=self.price_cents)


class ScrapIn(SaleIn):
    """``channel`` and ``price_cents`` count only for the reason ``sold``."""

    reason: ScrapReason
    note: str = Field(default="", max_length=SCRAP_NOTE_MAX_LENGTH)


class UnitsScrapIn(ScrapIn):
    unit_ids: list[UUID] = Field(min_length=1, max_length=UNITS_SELECTED_MAX)


class UnitScrapOut(BaseModel):
    scrapped: int
    already_scrapped: int = Field(description="Units that were out already; left alone.")

    @classmethod
    def from_scrap(cls, scrap: UnitScrap) -> Self:
        return cls(scrapped=scrap.scrapped, already_scrapped=scrap.already_scrapped)


class UnitMoveIn(_Request):
    unit_ids: list[UUID] = Field(min_length=1, max_length=UNITS_SELECTED_MAX)
    location_code: str = Field(
        min_length=1,
        max_length=44,
        examples=["R01-F02"],
        description="Where they go: a compartment, box or staging area.",
    )


class UnitMoveOut(BaseModel):
    moved: int = Field(description="Units that went there (labelled ones are stored).")
    already_there: int = Field(description="Units that lay there already; left alone.")
    reserved: int = Field(
        description="Of the moved units, those that went straight to a waiting order."
    )
    location: LocationOut

    @classmethod
    def from_move(cls, move: UnitMove) -> Self:
        return cls(
            moved=move.moved,
            already_there=move.already_there,
            reserved=move.reserved,
            location=LocationOut.of_place(move.location),
        )


class UnitRestoreIn(_Request):
    unit_ids: list[UUID] = Field(min_length=1, max_length=UNITS_SELECTED_MAX)
    location_code: str = Field(
        min_length=1,
        max_length=44,
        examples=["R01-F02"],
        description="Where they go back: a compartment, box or staging area.",
    )


class UnitRestoreOut(BaseModel):
    restored: int = Field(description="Scrapped units booked in again there.")
    already_there: int = Field(description="Units that lay there already; left alone.")
    reserved: int = Field(
        description="Of the restored units, those that went straight to a waiting order."
    )
    location: LocationOut

    @classmethod
    def from_restore(cls, restore: UnitRestore) -> Self:
        return cls(
            restored=restore.restored,
            already_there=restore.already_there,
            reserved=restore.reserved,
            location=LocationOut.of_place(restore.location),
        )


class UnitCorrectionIn(_Request):
    variant_id: UUID = Field(description="The variant the unit really is.")


class LocatedUnitOut(BaseModel):
    id: UUID
    code: str
    display_code: str
    status: UnitStatus
    variant_id: UUID
    title: str | None
    sku: str | None
    location_code: str | None
    order_number: str | None


class LocatedPartsOut(BaseModel):
    part: StockPartOut | None
    quantity: int
    location_code: str | None


class LocationContentsOut(BaseModel):
    location: LocationNodeOut
    ancestors: list[LocationOut] = Field(description="From the site down to the parent.")
    children: list[LocationNodeOut]
    units: list[LocatedUnitOut] = Field(description="In this location and below it, oldest first.")
    parts: list[LocatedPartsOut] = Field(
        description="Printed parts in this location and below it, by part number."
    )

    @classmethod
    def from_contents(cls, contents: LocationContents) -> Self:
        units = []
        for unit in contents.units:
            variant = contents.variants.get(unit.variant_id)
            location = contents.locations.get(unit.location_id) if unit.location_id else None
            units.append(
                LocatedUnitOut(
                    id=unit.id,
                    code=unit.code,
                    display_code=format_unit_code(unit.code),
                    status=unit.status,
                    variant_id=unit.variant_id,
                    title=variant.title if variant else None,
                    sku=variant.sku if variant else None,
                    location_code=location.code if location else None,
                    order_number=contents.order_numbers.get(unit.allocation_id)
                    if unit.allocation_id
                    else None,
                )
            )
        parts = []
        for entry in contents.parts:
            part = contents.part_infos.get(entry.part_id)
            location = contents.locations.get(entry.location_id)
            parts.append(
                LocatedPartsOut(
                    part=StockPartOut.from_part(part) if part else None,
                    quantity=entry.quantity,
                    location_code=location.code if location else None,
                )
            )
        return cls(
            location=LocationNodeOut.from_node(contents.node),
            ancestors=[
                LocationOut.from_location(location, has_children=True)
                for location in contents.ancestors
            ],
            children=[LocationNodeOut.from_node(child) for child in contents.children],
            units=units,
            parts=parts,
        )


class StockLineOut(BaseModel):
    variant_id: UUID
    variant: VariantRefOut | None
    labeled: int = Field(description="Labelled, not yet put away.")
    in_stock: int = Field(description="On the shelves and free: what the shop can sell.")
    allocated: int = Field(description="On the shelves, reserved for an order.")
    picked: int = Field(description="Picked for an order, being packed.")
    backordered: int = Field(description="Paid pieces still waiting for a unit.")

    @classmethod
    def from_line(cls, line: StockLine) -> Self:
        return cls(
            variant_id=line.variant_id,
            variant=VariantRefOut.from_variant(line.variant) if line.variant else None,
            labeled=line.labeled,
            in_stock=line.in_stock,
            allocated=line.allocated,
            picked=line.picked,
            backordered=line.backordered,
        )


class StockOut(BaseModel):
    items: list[StockLineOut]


# --- Stock by quantity (ADR 0028) ----------------------------------------------------


class PlaceStockOut(BaseModel):
    location: LocationOut
    place: str = Field(examples=["Regal 2, Boden 3"], description="How people call it.")
    variant_id: UUID
    variant: VariantRefOut | None
    free: int
    reserved: int

    @classmethod
    def from_line(cls, line: PlaceStock) -> Self:
        return cls(
            location=LocationOut.of_place(line.location),
            place=line.place,
            variant_id=line.variant_id,
            variant=VariantRefOut.from_variant(line.variant) if line.variant else None,
            free=line.free,
            reserved=line.reserved,
        )


class PlaceStockListOut(BaseModel):
    items: list[PlaceStockOut] = Field(description="Walking order of the places, then by model.")


class PlaceTotalOut(BaseModel):
    code: str
    place: str
    quantity: int

    @classmethod
    def from_total(cls, total: PlaceTotal) -> Self:
        return cls(code=total.location.code, place=total.place, quantity=total.quantity)


class ProductStockOut(BaseModel):
    product_id: UUID
    free: int
    reserved: int
    labeled: int = Field(description="Labelled the old way and never put away.")
    backordered: int = Field(description="Ordered pieces waiting for the workshop.")
    places: list[PlaceTotalOut] = Field(description="Where its pieces lie, most first.")

    @classmethod
    def from_stock(cls, stock: ProductStock) -> Self:
        return cls(
            product_id=stock.product_id,
            free=stock.free,
            reserved=stock.reserved,
            labeled=stock.labeled,
            backordered=stock.backordered,
            places=[PlaceTotalOut.from_total(total) for total in stock.places],
        )


class ProductStockListOut(BaseModel):
    items: list[ProductStockOut]


class ValueShareOut(BaseModel):
    key: str = Field(description="Finish or scale code, or the product id.")
    name: str = Field(examples=["Fertigmodell"])
    pieces: int
    value_cents: int
    cost_cents: int = Field(description="Material of the pieces whose cost is known.")
    cost_pieces: int = Field(description="Pieces whose cost is known.")

    @classmethod
    def from_share(cls, share: ValueShare) -> Self:
        return cls(
            key=share.key,
            name=share.name,
            pieces=share.pieces,
            value_cents=share.value_cents,
            cost_cents=share.cost_cents,
            cost_pieces=share.cost_pieces,
        )


class StockValueOut(BaseModel):
    """The store's worth: finished pieces lying in a place at today's gross shop price."""

    pieces: int = Field(description="Finished pieces lying in the store, free and reserved.")
    value_cents: int = Field(description="Their value at today's shop price, gross.")
    free_pieces: int
    free_cents: int = Field(description="The part the shop can still sell.")
    reserved_pieces: int
    reserved_cents: int = Field(description="The part promised to orders.")
    unpriced_pieces: int = Field(
        description="Pieces of variants the catalogue no longer has: not in the value."
    )
    by_finish: list[ValueShareOut] = Field(description="Per Ausführung, most valuable first.")
    by_scale: list[ValueShareOut] = Field(description="Per scale, most valuable first.")
    by_model: list[ValueShareOut] = Field(description="Per model, most valuable first.")
    part_pieces: int = Field(description="Printed parts in the boxes: no price of their own.")
    part_kinds: int = Field(description="Different parts among them.")
    cost_cents: int = Field(
        description="Herstellwert: material of the pieces whose cost is known (ADR 0035)."
    )
    cost_pieces: int = Field(
        description="Pieces whose kit has every amount and price; the rest lack one."
    )
    cost_value_cents: int = Field(
        description="Shop value of the pieces whose cost is known, to compare with."
    )

    @classmethod
    def from_value(cls, value: StockValue) -> Self:
        return cls(
            pieces=value.pieces,
            value_cents=value.value_cents,
            free_pieces=value.free_pieces,
            free_cents=value.free_cents,
            reserved_pieces=value.reserved_pieces,
            reserved_cents=value.reserved_cents,
            unpriced_pieces=value.unpriced_pieces,
            by_finish=[ValueShareOut.from_share(s) for s in value.by_finish],
            by_scale=[ValueShareOut.from_share(s) for s in value.by_scale],
            by_model=[ValueShareOut.from_share(s) for s in value.by_model],
            part_pieces=value.part_pieces,
            part_kinds=value.part_kinds,
            cost_cents=value.cost_cents,
            cost_pieces=value.cost_pieces,
            cost_value_cents=value.cost_value_cents,
        )


class WaitingOrderOut(BaseModel):
    order_id: UUID
    number: str = Field(examples=["MB-2026-00042"])
    placed_at: datetime
    quantity: int = Field(description="Pieces of this Ausführung the order waits for.")


class ToMakeOut(BaseModel):
    """An Ausführung the workshop must make for paid orders (*Zu fertigen*, ADR 0029)."""

    variant_id: UUID
    product_id: UUID | None = Field(description="Null if the model was deleted since.")
    model: str = Field(examples=["Stellwerk Altenau"])
    finish: str = Field(examples=["H0 · Fertigmodell, Rot"], description="Ausführung and colour.")
    sku: str
    quantity: int
    oldest_at: datetime = Field(description="When the oldest of the orders was placed.")
    orders: list[WaitingOrderOut] = Field(description="Oldest first.")

    @classmethod
    def from_row(cls, row: ToMake) -> Self:
        variant = row.variant
        return cls(
            variant_id=row.variant_id,
            product_id=variant.product_id if variant else None,
            model=variant.product_name if variant else "Gelöschtes Modell",
            finish=variant.variant_name if variant else "",
            sku=variant.sku if variant else "",
            quantity=row.quantity,
            oldest_at=row.oldest_at,
            orders=[
                WaitingOrderOut(
                    order_id=order.order_id,
                    number=order.number,
                    placed_at=order.placed_at,
                    quantity=order.quantity,
                )
                for order in row.orders
            ],
        )


class ToMakeListOut(BaseModel):
    items: list[ToMakeOut] = Field(description="The longest waiting first.")
    quantity: int = Field(description="Pieces to make in all, for the count in the menu.")


class StockMoveIn(_Request):
    variant_id: UUID
    from_location: str = Field(min_length=1, max_length=44, examples=["R01-B02"])
    to_location: str = Field(min_length=1, max_length=44, examples=["R02-B01"])
    quantity: int = Field(ge=1, le=STOCK_QUANTITY_MAX)


class StockMoveOut(BaseModel):
    moved: int
    from_location: LocationOut
    to_location: LocationOut

    @classmethod
    def from_result(cls, result: MoveResult) -> Self:
        return cls(
            moved=result.moved,
            from_location=LocationOut.of_place(result.source),
            to_location=LocationOut.of_place(result.target),
        )


class StockScrapIn(SaleIn):
    """``channel`` and ``price_cents`` (per piece) count only for the reason ``sold``."""

    variant_id: UUID
    location_code: str | None = Field(
        default=None, max_length=44, description="From this place; without one the oldest anywhere."
    )
    quantity: int = Field(ge=1, le=STOCK_QUANTITY_MAX)
    reason: ScrapReason
    note: str = Field(default="", max_length=SCRAP_NOTE_MAX_LENGTH)


class StockScrapOut(BaseModel):
    scrapped: int
    sources: list[PlaceTotalOut]

    @classmethod
    def from_result(cls, result: ScrapResult) -> Self:
        return cls(
            scrapped=result.scrapped,
            sources=[PlaceTotalOut.from_total(total) for total in result.sources],
        )


class CountLineIn(_Request):
    variant_id: UUID
    location_code: str = Field(min_length=1, max_length=44)
    expected: int = Field(ge=0, description="Free and reserved pieces the Stellwerk showed.")
    counted: int = Field(ge=0, le=STOCK_QUANTITY_MAX)

    def to_line(self) -> CountLine:
        return CountLine(
            variant_id=self.variant_id,
            location_code=self.location_code,
            expected=self.expected,
            counted=self.counted,
        )


class StockCountIn(_Request):
    lines: list[CountLineIn] = Field(min_length=1, max_length=COUNT_LINES_MAX)


class StockCountOut(BaseModel):
    missing: int = Field(description="Pieces taken out as missing.")
    added: int = Field(description="New pieces booked in where more lay.")
    reserved: int = Field(description="Of the added ones, those a waiting order got.")

    @classmethod
    def from_result(cls, result: CountResult) -> Self:
        return cls(missing=result.missing, added=result.added, reserved=result.reserved)


class StockHistoryRowOut(BaseModel):
    occurred_at: datetime
    staff_name: str | None
    reason: MovementReason
    variant_id: UUID
    variant: VariantRefOut | None
    quantity: int = Field(description="Pieces this booking moved.")
    from_location: str | None
    from_place: str | None
    to_location: str | None
    to_place: str | None
    scan: bool = Field(description="Booked by the scanner.")

    @classmethod
    def from_row(cls, row: HistoryRow) -> Self:
        return cls(
            occurred_at=row.occurred_at,
            staff_name=row.staff_name,
            reason=row.reason,
            variant_id=row.variant_id,
            variant=VariantRefOut.from_variant(row.variant) if row.variant else None,
            quantity=row.quantity,
            from_location=row.from_location.code if row.from_location else None,
            from_place=row.from_place,
            to_location=row.to_location.code if row.to_location else None,
            to_place=row.to_place,
            scan=row.scan,
        )


class StockHistoryOut(BaseModel):
    items: list[StockHistoryRowOut] = Field(description="Newest first.")


class ShelfIn(_Request):
    name: str = Field(
        default="",
        max_length=LOCATION_NAME_MAX_LENGTH,
        examples=["Regal 2"],
        description="Empty: Regal N.",
    )
    levels: int = Field(ge=0, le=SHELF_LEVELS_MAX, description="Böden; 0: the shelf holds goods.")


class ShelfOut(BaseModel):
    shelf: LocationOut
    levels: list[LocationOut] = Field(description="Boden 1 … N.")

    @classmethod
    def from_shelf(cls, created: NewShelf) -> Self:
        return cls(
            shelf=LocationOut.from_location(created.shelf, has_children=bool(created.levels)),
            levels=[LocationOut.of_place(level) for level in created.levels],
        )


# --- Scans ----------------------------------------------------------------------------


class ScanIn(_Request):
    scan_id: UUID = Field(description="Generated on the device; repeat it when retrying.")
    raw: str = Field(min_length=1, max_length=MAX_RAW_LENGTH, examples=["2000000000428"])
    mode: ScanMode
    source: Literal["camera", "scanner", "keyboard"]
    context: dict[Literal["location_code", "order_id", "reason", "channel"], str] = Field(
        default_factory=dict,
        description=f"`{LOCATION_CONTEXT}` when putting away (and, optionally, booking out), "
        f"`{ORDER_CONTEXT}` when picking, `{REASON_CONTEXT}` when booking out "
        "(`sold`, `damaged`, `missing`, `mistake`; default `sold`) and with `sold` "
        f"`{CHANNEL_CONTEXT}` (`fair`, `store`, `private`, `other`).",
    )
    quantity: int = Field(
        default=1,
        ge=1,
        le=SCAN_QUANTITY_MAX,
        description="Pieces a model's label stands for when putting away or booking out; "
        "the other modes book one piece.",
    )


class ScanResolvedOut(BaseModel):
    kind: CodeKind
    code: str


class ScanUnitOut(BaseModel):
    code: str
    status: UnitStatus
    variant_id: UUID
    title: str | None
    sku: str | None
    location_code: str | None
    order_id: UUID | None
    order_number: str | None


class ScanLocationOut(BaseModel):
    code: str
    name: str
    kind: LocationKind
    holds_goods: bool
    unit_count: int
    part_count: int


class ScanPartPlaceOut(BaseModel):
    code: str
    quantity: int


class ScanPartOut(BaseModel):
    part_id: UUID
    part_number: str
    name: str
    scale_code: str
    total: int
    incoming: int = Field(description="Still in receiving.")
    locations: list[ScanPartPlaceOut] = Field(description="The first few, in walking order.")


class ScanPartEffectOut(BaseModel):
    quantity: int = Field(description="Parts put into the location from receiving.")
    to_location: str
    in_location: int = Field(description="Parts of it in the location now.")
    print_jobs: list[int] = Field(description="Numbers of the plates they came off.")


class ScanVariantOut(BaseModel):
    variant_id: UUID
    title: str
    sku: str
    free_units: int
    free_here: int | None = Field(
        default=None, description="Free pieces of it in the chosen location, if one is chosen."
    )


class ScanEffectOut(BaseModel):
    unit_code: str | None = Field(description="The unit the scan moved.")
    from_status: UnitStatus | None
    to_status: UnitStatus
    from_location: str | None
    to_location: str | None
    reserved_for: str | None = Field(description="Order number a stored unit went to at once.")
    released_unit: str | None = Field(description="Unit given back when another one was picked.")


class ScanPlaceOut(BaseModel):
    code: str
    quantity: int


class ScanStockEffectOut(BaseModel):
    """What a model's label booked in or out: several pieces in one scan."""

    quantity: int = Field(description="Pieces booked in or out.")
    location: str | None = Field(
        description="Where they went (putting away) or came from (booking out from one place)."
    )
    in_location: int | None = Field(description="Pieces of the model lying there now.")
    stored: int = Field(description="Putting away: labelled pieces that were put away.")
    created: int = Field(description="Putting away: new pieces booked straight into stock.")
    reserved: int = Field(description="Putting away: of them, pieces a waiting order got.")
    reserved_for: list[str] = Field(description="Numbers of the orders that got them.")
    reason: ScrapReason | None = Field(description="Booking out: why they left the stock.")
    from_locations: list[ScanPlaceOut] = Field(
        description="Booking out: where they came from, by code."
    )


class ScanProgressOut(BaseModel):
    picked: int
    total: int


class ScanExpectedOut(BaseModel):
    unit_code: str | None
    sku: str
    title: str
    location_code: str | None
    location_name: str | None


# Since one code names a model (ADR 0027), scans no longer answer "already_there",
# "unit_gone", "unit_picked", "put_away", "move", "already_picked",
# "reserved_for_other_order", "unit_not_stored" or "no_unit_to_store"; they stay for the
# answers stored before, which a repeated scan id gets again.
ScanMessage = Literal[
    "unknown_code",
    "not_found",
    "unit",
    "location",
    "variant",
    "location_selected",
    "location_required",
    "location_unknown",
    "holds_no_goods",
    "already_there",
    "unit_gone",
    "unit_picked",
    "put_away",
    "move",
    "scan_unit_label",
    "order_unknown",
    "order_not_pickable",
    "picked",
    "already_picked",
    "reserved_for_other_order",
    "variant_complete",
    "not_in_order",
    "unit_not_stored",
    "no_unit_to_store",
    "variant_not_in_stock",
    "part",
    "parts_stored",
    "no_parts_to_store",
    "booked_in",
    "booked_out",
    "not_enough_free",
    "book_in_not_allowed",
]


class ScanOut(BaseModel):
    """The answer to a scan; the same scan id always gets the same answer."""

    scan_id: UUID
    mode: ScanMode
    quantity: int = Field(default=1, description="Pieces the scan was asked to book.")
    outcome: ScanOutcome
    message: ScanMessage = Field(description="Stable code the client turns into text.")
    resolved: ScanResolvedOut | None
    unit: ScanUnitOut | None
    location: ScanLocationOut | None
    variant: ScanVariantOut | None
    part: ScanPartOut | None
    effect: ScanEffectOut | None
    part_effect: ScanPartEffectOut | None
    stock_effect: ScanStockEffectOut | None = None
    progress: ScanProgressOut | None
    next_expected: ScanExpectedOut | None
    undoable: bool
    undone: bool


# --- Picking --------------------------------------------------------------------------


class PickItemOut(BaseModel):
    allocation_id: UUID
    order_line_id: UUID
    position: int
    piece: int
    variant_id: UUID
    sku: str
    title: str
    state: PieceState
    unit_code: str | None
    location: LocationOut | None
    place: str | None = Field(default=None, examples=["Regal 2, Boden 3"])

    @classmethod
    def from_item(cls, item: PickItem) -> Self:
        return cls(
            allocation_id=item.allocation_id,
            order_line_id=item.order_line_id,
            position=item.position,
            piece=item.piece,
            variant_id=item.variant_id,
            sku=item.sku,
            title=item.title,
            state=item.state,
            unit_code=item.unit_code,
            location=LocationOut.of_place(item.location) if item.location else None,
            place=item.place,
        )


class PickListOut(BaseModel):
    order_id: UUID
    order_number: str
    order_status: OrderStatus
    ship_recipient: str
    allocated: bool = Field(description="False for an order paid before the workshop allocated.")
    complete: bool = Field(description="Every piece picked: the parcel can be packed.")
    picked: int
    total: int
    items: list[PickItemOut] = Field(description="Walking order: by location, backorders after.")

    @classmethod
    def from_pick_list(cls, pick_list: PickList) -> Self:
        order = pick_list.order
        return cls(
            order_id=order.id,
            order_number=order.number,
            order_status=order.status,
            ship_recipient=order.ship_recipient,
            allocated=pick_list.is_allocated,
            complete=pick_list.is_complete,
            picked=pick_list.picked,
            total=pick_list.total,
            items=[PickItemOut.from_item(item) for item in pick_list.items],
        )


# --- Labels ---------------------------------------------------------------------------


class LabelFormat(StrEnum):
    PDF = "pdf"
    """For printing from the browser or a PDF viewer."""
    PNG = "png"
    """Pictures at 300 dpi, for the Brother apps (iPrint&Label, P-touch Editor)."""


class VariantLabelsIn(_Request):
    variant_id: UUID
    quantity: int = Field(ge=1, le=LABELS_PER_PRINT_MAX, description="How many labels.")

    def to_request(self) -> VariantLabels:
        return VariantLabels(variant_id=self.variant_id, quantity=self.quantity)


class LabelsIn(_Request):
    unit_codes: list[Annotated[str, Field(max_length=20)]] = Field(
        default_factory=list,
        max_length=LABELS_PER_PRINT_MAX,
        description="A unit's label is its model's label.",
    )
    variants: list[VariantLabelsIn] = Field(
        default_factory=list,
        max_length=LABELS_PER_PRINT_MAX,
        description="Model labels, without making a unit; printed after the units' labels.",
    )
    location_codes: list[Annotated[str, Field(max_length=44)]] = Field(
        default_factory=list, max_length=LABELS_PER_PRINT_MAX
    )
    part_numbers: list[Annotated[str, Field(max_length=PART_NUMBER_MAX_LENGTH)]] = Field(
        default_factory=list, max_length=LABELS_PER_PRINT_MAX
    )
    sheet: LabelSheet = Field(
        description="`a4_70x37`: A4 sheet, 3 x 8 labels; `ql_62x29`: Brother QL, 62 mm roll."
    )
    skip: int = Field(
        default=0,
        ge=0,
        lt=A4_LABELS_PER_SHEET,
        description="Labels of a started A4 sheet to leave empty.",
    )
    format: LabelFormat = Field(
        default=LabelFormat.PDF,
        description="`png` only for the QL roll: one picture per label; several come as ZIP.",
    )

    @model_validator(mode="after")
    def _png_only_on_the_roll(self) -> Self:
        if self.format is LabelFormat.PNG and self.sheet is not LabelSheet.QL_62X29:
            msg = "pictures exist for the QL roll only, not for A4 sheets"
            raise ValueError(msg)
        return self


# --- Assembly -------------------------------------------------------------------------


class AssemblyTakeOut(BaseModel):
    location_code: str
    location_name: str
    quantity: int


class AssemblyPartOut(BaseModel):
    part: StockPartOut
    per_kit: int
    needed: int
    available: int
    missing: int
    takes: list[AssemblyTakeOut] = Field(description="Where to take them, in walking order.")

    @classmethod
    def from_planned(cls, planned: PlannedPart) -> Self:
        need = planned.need
        return cls(
            part=StockPartOut.from_part(planned.part),
            per_kit=need.per_kit,
            needed=need.needed,
            available=need.available,
            missing=need.missing,
            takes=[
                AssemblyTakeOut(
                    location_code=take.location.code,
                    location_name=take.location.name,
                    quantity=take.quantity,
                )
                for take in planned.takes
            ],
        )


class AssemblyPlanOut(BaseModel):
    variant: VariantRefOut
    quantity: int = Field(description="Kits to assemble.")
    parts: list[AssemblyPartOut] = Field(description="In the order of the bill of materials.")
    possible: int = Field(description="Kits the parts in stock suffice for.")
    ready: bool = Field(description="Every part is there for the kits asked for.")

    @classmethod
    def from_plan(cls, plan: AssemblyPlan) -> Self:
        return cls(
            variant=VariantRefOut.from_variant(plan.variant),
            quantity=plan.kits,
            parts=[AssemblyPartOut.from_planned(planned) for planned in plan.parts],
            possible=plan.possible,
            ready=plan.ready,
        )


class AssemblyIn(_Request):
    variant_id: UUID
    quantity: int = Field(ge=1, le=KITS_PER_ASSEMBLY_MAX, description="Kits to assemble.")
    location_code: str | None = Field(
        default=None,
        max_length=44,
        description="Put the new units away here at once; otherwise they wait for a scan.",
    )


class AssemblyOut(BaseModel):
    plan: AssemblyPlanOut
    units: list[UnitOut] = Field(description="The new units, ready for their labels.")

    @classmethod
    def from_assembly(cls, assembly: Assembly) -> Self:
        return cls(
            plan=AssemblyPlanOut.from_plan(assembly.plan),
            units=[UnitOut.from_view(view) for view in assembly.units],
        )


# --- Shop -----------------------------------------------------------------------------


class VariantAvailabilityOut(BaseModel):
    variant_id: UUID
    availability: Availability = Field(
        description="`in_stock`: ships at once; `made_to_order`: printed for the customer; "
        "`unavailable`: not for sale right now."
    )
    free_units: int
    lead_time_min_weeks: int | None = Field(description="Set for variants made to order.")
    lead_time_max_weeks: int | None
    preorder: bool = Field(
        default=False, description='Beyond the stock a pre-order, "Vorbestellen" (ADR 0041).'
    )
    available_from: date | None = Field(
        default=None, description="Expected shipping day of a pre-order."
    )

    @classmethod
    def from_availability(cls, item: VariantAvailability) -> Self:
        lead_time = item.lead_time_weeks
        return cls(
            variant_id=item.variant_id,
            availability=item.availability,
            free_units=item.free_units,
            lead_time_min_weeks=lead_time[0] if lead_time else None,
            lead_time_max_weeks=lead_time[1] if lead_time else None,
            preorder=item.preorder,
            available_from=item.available_from,
        )


class AvailabilityOut(BaseModel):
    items: list[VariantAvailabilityOut]


# --- Till (ADR 0041) --------------------------------------------------------------------


class TillLineOut(BaseModel):
    """A line of a sale at the SumUp till that somebody still has to look at."""

    id: UUID
    transaction_code: str = Field(examples=["TAAA6QKZUQK"], description="SumUp's receipt.")
    sold_at: datetime
    payment: TillPayment
    name: str = Field(examples=["EDK 6 Knickausleger TT 1:120"], description="As in SumUp.")
    quantity: int
    booked: int = Field(description="Pieces already booked out.")
    unit_price_cents: int = Field(description="Gross price of one piece at the till.")
    state: TillLineState
    variant: VariantRefOut | None = Field(description="What its name is assigned to.")

    @classmethod
    def from_view(cls, view: TillLineView) -> Self:
        line = view.line
        return cls(
            id=line.id,
            transaction_code=line.transaction_code,
            sold_at=line.sold_at,
            payment=line.payment,
            name=line.name,
            quantity=line.quantity,
            booked=line.booked,
            unit_price_cents=line.unit_price_cents,
            state=line.state,
            variant=VariantRefOut.from_variant(view.variant) if view.variant else None,
        )


class TillItemOut(BaseModel):
    """A name in the SumUp app and what it sells."""

    name: str
    ignored: bool = Field(description="No model: its sales book nothing.")
    variant: VariantRefOut | None
    updated_at: datetime

    @classmethod
    def from_view(cls, view: TillItemView) -> Self:
        return cls(
            name=view.item.name,
            ignored=view.item.ignored,
            variant=VariantRefOut.from_variant(view.variant) if view.variant else None,
            updated_at=view.item.updated_at,
        )


class TillOut(BaseModel):
    enabled: bool = Field(description="Whether the till's sales are fetched (SumUp is set up).")
    since: datetime | None = Field(description="Sales from this moment on are fetched.")
    last_sync_at: datetime | None
    last_error: str = Field(description="Why the last fetch failed; empty when it worked.")
    booked_today: int = Field(description="Pieces the till booked out by itself today.")
    open: list[TillLineOut] = Field(description="Newest first.")
    items: list[TillItemOut]

    @classmethod
    def from_overview(cls, overview: TillOverview) -> Self:
        state = overview.state
        return cls(
            enabled=overview.enabled,
            since=state.since if state else None,
            last_sync_at=state.last_sync_at if state else None,
            last_error=state.last_error if state else "",
            booked_today=overview.booked_today,
            open=[TillLineOut.from_view(view) for view in overview.open],
            items=[TillItemOut.from_view(view) for view in overview.items],
        )


class TillItemIn(_Request):
    """What a name of the till sells: a variant, nothing (``ignored``), or not yet known."""

    name: str = Field(min_length=1, max_length=TILL_NAME_MAX_LENGTH)
    variant_id: UUID | None = None
    ignored: bool = False
