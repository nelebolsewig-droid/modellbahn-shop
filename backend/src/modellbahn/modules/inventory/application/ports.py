"""What the inventory use cases need from the outside world, as protocols.

The infrastructure layer implements them; tests may substitute their own.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from types import TracebackType
from typing import Protocol, Self
from uuid import UUID

from modellbahn.modules.catalog.contracts.variants import SaleVariant
from modellbahn.modules.inventory.domain.model import (
    Allocation,
    LedgerEntry,
    Location,
    Scan,
    Unit,
    UnitStatus,
)
from modellbahn.modules.inventory.domain.parts import PartLedgerEntry, PartReceipt, PartStock
from modellbahn.modules.inventory.domain.till import (
    TillItem,
    TillLine,
    TillLineState,
    TillProduct,
    TillSale,
    TillState,
)
from modellbahn.modules.manufacturing.contracts.parts import (
    KitPart,
    PartInfo,
    PrintJobInfo,
    PrintJobYield,
)
from modellbahn.modules.sales.contracts.orders import OrderRef, OrderStatus, OrderSummary
from modellbahn.platform.events import DomainEvent


@dataclass(frozen=True, slots=True)
class PlaceCount:
    """How many units of a variant lie in one location in one state."""

    variant_id: UUID
    location_id: UUID
    status: UnitStatus
    count: int


@dataclass(frozen=True, slots=True)
class StockCount:
    """How many units of a variant are in one state."""

    variant_id: UUID
    status: UnitStatus
    count: int


class LocationRepository(Protocol):
    async def get(self, location_id: UUID) -> Location | None: ...

    async def get_by_code(self, code: str, *, for_update: bool = False) -> Location | None:
        """The location in use with ``code``; a given-up one is not found."""
        ...

    async def by_ids(self, location_ids: Collection[UUID]) -> dict[UUID, Location]: ...

    async def tree(self, *, with_retired: bool = False) -> list[Location]:
        """Every location in use, ordered by path (each parent before its children);
        ``with_retired`` adds the given-up ones, for the history."""
        ...

    async def subtree(self, location: Location) -> list[Location]:
        """The location and everything in use below it, ordered by path."""
        ...

    def add(self, location: Location) -> None: ...

    async def delete(self, location: Location) -> None: ...

    async def has_children(self, location_id: UUID) -> bool:
        """True if a location in use lies directly below it."""
        ...

    async def referenced(self, location_id: UUID) -> bool:
        """True if the journal, the part store or another location (also a given-up one)
        still points at it, so it cannot be deleted, only given up."""
        ...

    async def in_journal(self, location_id: UUID) -> bool:
        """True if any movement went into or out of the location."""
        ...

    async def unit_counts(self) -> dict[UUID, int]:
        """Units lying in each location (only locations that hold any)."""
        ...


class UnitRepository(Protocol):
    async def get(self, unit_id: UUID, *, for_update: bool = False) -> Unit | None: ...

    async def get_by_code(self, code: str, *, for_update: bool = False) -> Unit | None: ...

    async def lock(self, unit_ids: Collection[UUID], *, skip_locked: bool = False) -> list[Unit]:
        """The units with these ids (unknown ids are missing), locked one after the other
        by id, so two requests over the same units never wait for each other crosswise.
        With ``skip_locked`` the units another transaction holds are left out instead of
        waited for."""
        ...

    async def existing_codes(self, codes: Collection[str]) -> set[str]: ...

    def add(self, unit: Unit) -> None: ...

    async def in_locations(self, location_ids: Collection[UUID]) -> list[Unit]:
        """Units lying in the locations, oldest first."""
        ...

    async def listed(
        self,
        *,
        variant_id: UUID | None,
        statuses: Collection[UnitStatus] | None,
        limit: int,
    ) -> list[Unit]:
        """Units oldest first, of the variant and in the states (``None``: any)."""
        ...

    async def oldest(
        self,
        variant_id: UUID,
        status: UnitStatus | Collection[UnitStatus],
        *,
        location_id: UUID | None = None,
        limit: int | None,
        exclude: Collection[UUID] = (),
    ) -> list[UUID]:
        """Ids of up to ``limit`` (``None``: all) units of the variant in ``status`` (lying
        in the location, if one is given), oldest first, leaving out the ids in
        ``exclude``. Nothing is locked: callers lock them with :meth:`lock` and look again."""
        ...

    async def place_counts(
        self, *, variant_ids: Collection[UUID] | None = None, location_id: UUID | None = None
    ) -> list[PlaceCount]:
        """Units lying in locations, per variant, location and state; ``None``: all."""
        ...

    async def oldest_free(self, variant_id: UUID, *, limit: int) -> list[Unit]:
        """Free units of the variant, oldest first, locked; units others lock are skipped."""
        ...

    async def scrapped_with_note(self, note: str) -> int:
        """How many units left the stock with exactly this note (replacements, ADR 0061)."""
        ...

    async def serving(
        self, allocation_ids: Collection[UUID], *, for_update: bool = False
    ) -> dict[UUID, Unit]:
        """The unit that serves each allocation (allocations without one are missing)."""
        ...

    async def counts(self, variant_ids: Collection[UUID] | None = None) -> list[StockCount]:
        """Units per variant and state; ``None`` for every variant."""
        ...


class AllocationRepository(Protocol):
    async def get(self, allocation_id: UUID) -> Allocation | None: ...

    async def by_ids(self, allocation_ids: Collection[UUID]) -> dict[UUID, Allocation]: ...

    async def for_order(self, order_id: UUID, *, for_update: bool = False) -> list[Allocation]:
        """The order's allocations, by line and piece."""
        ...

    async def oldest_backorder(self, variant_id: UUID) -> Allocation | None:
        """The open allocation of the variant that waits longest for a unit, locked.

        Allocations another transaction has locked are skipped.
        """
        ...

    async def backorder_counts(
        self, variant_ids: Collection[UUID] | None = None
    ) -> dict[UUID, int]:
        """Open allocations without a unit, per variant."""
        ...

    async def backorders(self) -> list[Allocation]:
        """Every open allocation without a unit (what the workshop must make), oldest first."""
        ...

    def add(self, allocation: Allocation) -> None: ...


class LedgerRepository(Protocol):
    def add(self, entry: LedgerEntry) -> None: ...

    async def for_unit(self, unit_id: UUID) -> list[LedgerEntry]:
        """The unit's history, oldest first."""
        ...

    async def for_scan(self, scan_id: UUID) -> list[LedgerEntry]:
        """What a scan booked, in the order it was booked."""
        ...

    async def latest_for_variants(
        self, variant_ids: Collection[UUID], *, limit: int
    ) -> list[LedgerEntry]:
        """The latest ``limit`` entries of units of the variants, newest first."""
        ...


class PartStockRepository(Protocol):
    async def lock(self, part_id: UUID, location_id: UUID, *, now: datetime) -> PartStock:
        """The part's stock in the location, locked; created at 0 if there was none."""
        ...

    async def for_parts(
        self, part_ids: Collection[UUID], *, for_update: bool = False
    ) -> list[PartStock]:
        """The locations holding any of the parts (quantity above 0), by part and location.

        Locked rows are locked in that order, so two assemblies never wait for each other
        the other way round.
        """
        ...

    async def in_locations(self, location_ids: Collection[UUID]) -> list[PartStock]:
        """What lies in the locations (quantity above 0)."""
        ...

    async def totals(self) -> dict[UUID, int]:
        """Parts in stock, per part (only parts with any)."""
        ...

    async def location_totals(self) -> dict[UUID, int]:
        """Parts lying in each location (only locations that hold any)."""
        ...


class PartReceiptRepository(Protocol):
    async def get(self, receipt_id: UUID, *, for_update: bool = False) -> PartReceipt | None: ...

    async def by_ids(self, receipt_ids: Collection[UUID]) -> dict[UUID, PartReceipt]: ...

    async def for_job(self, print_job_id: UUID) -> list[PartReceipt]: ...

    async def open(
        self, part_id: UUID | None = None, *, for_update: bool = False
    ) -> list[PartReceipt]:
        """Receipts with parts still waiting for a box, oldest first; of one part or all."""
        ...

    def add(self, receipt: PartReceipt) -> None: ...


class PartLedgerRepository(Protocol):
    def add(self, entry: PartLedgerEntry) -> None: ...

    async def for_scan(self, scan_id: UUID) -> list[PartLedgerEntry]:
        """What a scan booked, in the order it was booked."""
        ...

    async def for_unit(self, unit_id: UUID) -> list[PartLedgerEntry]:
        """The parts a unit was assembled from."""
        ...

    async def for_part(self, part_id: UUID, *, limit: int) -> list[PartLedgerEntry]:
        """The part's latest movements, newest first."""
        ...

    async def mentions(self, location_id: UUID) -> bool:
        """True if any parts went into or out of the location."""
        ...


class ScanRepository(Protocol):
    async def get(self, scan_id: UUID, *, for_update: bool = False) -> Scan | None: ...

    def add(self, scan: Scan) -> None: ...


class Catalog(Protocol):
    """The catalogue's variants, as the shop sells them right now."""

    async def variants(self, variant_ids: Collection[UUID]) -> dict[UUID, SaleVariant]: ...

    async def variant_by_gtin(self, gtin: str) -> SaleVariant | None: ...

    async def product_variants(self, slug: str) -> list[SaleVariant]: ...

    async def variants_of_product(self, product_id: UUID) -> list[SaleVariant]:
        """Every variant of the product, whatever its state (empty for no such product)."""
        ...


class Orders(Protocol):
    """What inventory may ask the sales module."""

    async def summary(self, order_id: UUID) -> OrderSummary | None: ...

    async def status(self, order_id: UUID) -> OrderStatus | None: ...

    async def refs(self, order_ids: Collection[UUID]) -> dict[UUID, OrderRef]: ...

    async def numbers(self, order_ids: Collection[UUID]) -> dict[UUID, str]: ...


class Manufacturing(Protocol):
    """What inventory may ask the manufacturing module: parts, kits, finished plates."""

    async def parts(self, part_ids: Collection[UUID]) -> dict[UUID, PartInfo]: ...

    async def part_by_number(self, part_number: str) -> PartInfo | None: ...

    async def bill_of_materials(self, product_scale_id: UUID) -> list[KitPart]: ...

    async def kit_material_costs(
        self, product_scale_ids: Collection[UUID]
    ) -> dict[UUID, Decimal | None]:
        """Cents of material per kit, per product scale (``None``: not all known)."""
        ...

    async def print_jobs(self, job_ids: Collection[UUID]) -> dict[UUID, PrintJobInfo]: ...

    async def print_job_yield(self, job_id: UUID) -> PrintJobYield | None: ...


class TillRepository(Protocol):
    """The till's state, its assigned names and the lines of its sales (ADR 0041)."""

    async def state(self, *, for_update: bool = False) -> TillState | None: ...

    async def save_state(self, state: TillState) -> None:
        """Insert or update the one row."""
        ...

    async def known_codes(self, codes: Collection[str]) -> set[str]: ...

    async def add_line(self, line: TillLine) -> None: ...

    async def update_line(self, line: TillLine) -> None: ...

    async def line(self, line_id: UUID, *, for_update: bool = False) -> TillLine | None: ...

    async def lines(
        self,
        states: Collection[TillLineState],
        *,
        key: str | None = None,
        sold_since: datetime | None = None,
        limit: int | None = None,
        newest_first: bool = False,
        for_update: bool = False,
    ) -> list[TillLine]:
        """Lines in ``states`` (of the name ``key``, sold since ``sold_since``, if given),
        oldest first unless ``newest_first``."""
        ...

    async def items(self, keys: Collection[str] | None = None) -> dict[str, TillItem]:
        """The assigned names (``None``: all of them), by key."""
        ...

    async def save_item(self, item: TillItem) -> None:
        """Insert or update."""
        ...


class Fairs(Protocol):
    """What inventory may ask the site module: whether a fair runs on a day."""

    async def fair_on(self, day: date) -> str | None: ...


class TillGateway(Protocol):
    """The till's provider: its successful card and cash sales since a moment.

    Raises :class:`TillUnavailableError` when it cannot be asked.
    """

    async def sales_since(self, since: datetime) -> list[TillSale]:
        """The sales without their products (``products`` empty), oldest first."""
        ...

    async def products(self, sale: TillSale) -> tuple[TillProduct, ...]:
        """What was sold; a sale without articles is one line of its total."""
        ...

    async def aclose(self) -> None: ...


class Staff(Protocol):
    """Who booked what: the identity module's display names."""

    async def names(self, account_ids: Collection[UUID]) -> dict[UUID, str]: ...


class InventoryUnitOfWork(Protocol):
    """One transaction over the inventory repositories (see ``platform.uow``)."""

    @property
    def locations(self) -> LocationRepository: ...

    @property
    def units(self) -> UnitRepository: ...

    @property
    def allocations(self) -> AllocationRepository: ...

    @property
    def ledger(self) -> LedgerRepository: ...

    @property
    def scans(self) -> ScanRepository: ...

    @property
    def part_stock(self) -> PartStockRepository: ...

    @property
    def receipts(self) -> PartReceiptRepository: ...

    @property
    def part_ledger(self) -> PartLedgerRepository: ...

    @property
    def catalog(self) -> Catalog: ...

    @property
    def manufacturing(self) -> Manufacturing: ...

    @property
    def orders(self) -> Orders: ...

    @property
    def staff(self) -> Staff: ...

    @property
    def till(self) -> TillRepository: ...

    @property
    def fairs(self) -> Fairs: ...

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    def publish(self, *events: DomainEvent) -> None: ...

    async def flush(self) -> None: ...

    async def commit(self) -> None: ...


class LabelSheet(StrEnum):
    """The label stock the printer is loaded with."""

    A4_70X37 = "a4_70x37"
    """A4 sheets with 3 x 8 labels of 70 x 37 mm (e.g. Avery Zweckform 3474), any printer."""
    QL_62X29 = "ql_62x29"
    """Brother QL with the 62 mm endless roll (DK-22205), one label of 62 x 29 mm per page."""


@dataclass(frozen=True, slots=True)
class Label:
    """What one label shows: barcodes for scanners and tills, and text for people.

    A model's label carries the variant's EAN-13 only: the till (SumUp) knows the
    article by it, and the workshop's scanner books the model by it. A location's label
    carries only the Code 128 with its code, and so does a part's label (on the box the
    parts lie in) with the part number.
    """

    caption: str
    """What the label marks (``Modell``, ``Lagerplatz``, ``Teil``), set small at the top."""
    code_text: str
    """The code as people read it: ``R02-F04-B12`` or a part number (empty for a model)."""
    code128: str
    """The data of the Code 128: the location code or the part number (empty for a model)."""
    title: str
    detail: str
    reference: str
    """A line in monospace: the article number, or the location's path."""
    ean13: str | None = None
    """The variant's EAN-13 (models only)."""
    price: str = ""
    """What the piece costs, as the till charges it (``79,90 €``); empty if not for sale."""


class LabelRenderer(Protocol):
    """Turns label contents into a printable document (PDF)."""

    def render(
        self, labels: Sequence[Label], *, sheet: LabelSheet, skip: int, title: str = ""
    ) -> bytes:
        """``skip`` leaves that many labels of a started A4 sheet empty; ``title`` names
        the document (what "Save as PDF" proposes)."""
        ...
