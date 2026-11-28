"""The inventory model: where things lie, every finished piece on its own, and who gets it.

*Locations* form a tree: site → shelf → compartment → box (and staging areas on the
site, such as the packing table). Compartments, boxes and staging areas hold goods, and a
shelf does too as long as nothing lies below it (a shelf without Böden; the application
checks that part, since a location does not know its children).
A location's code is printed on its label, so it never changes and the tree is never
rearranged; the name may change.

A *unit* is one finished piece with its own code, from labelling to shipping. The code
is the system's: a label names the model (its variant's EAN-13), and the workshop says
how many pieces it books; which units that are, the system decides (ADR 0027).

    labeled ─▶ in_stock ─▶ allocated ─▶ picked ─▶ shipped
                  ▲            │           │
                  └─ release ──┘           └─ release (order cancelled) ─▶ labeled

Any unit that has not left the workshop can be scrapped; a scrapped one can be booked in
again (restored) into a location. A unit labelled as the wrong variant is corrected as
long as no order has touched it. Every change of a unit returns a :class:`Movement`,
which the journal keeps for good (``stock_ledger``); undoing a scan books the movements
backwards instead of deleting them.

An *allocation* is one piece of an order line. It is backordered while no unit points to
it, reserved while one is allocated to it, picked once that unit is taken from the shelf.

Plain dataclasses without any framework, mapped imperatively by the infrastructure.
Every method that depends on time takes ``now``.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from typing import Final
from uuid import UUID

from modellbahn.modules.inventory.domain.codes import SEGMENT
from modellbahn.modules.inventory.domain.errors import (
    InvalidFieldError,
    InvalidUnitStateError,
    UnitNotCorrectableError,
    UnitsNotMovableError,
    UnitsNotRestorableError,
    UnitsNotScrappableError,
)
from modellbahn.platform.events import JsonObject
from modellbahn.platform.ids import new_id

LOCATION_NAME_MAX_LENGTH: Final = 60
SCRAP_NOTE_MAX_LENGTH: Final = 200
UNITS_PER_BATCH_MAX: Final = 200
"""New pieces labelled at once."""
SCAN_QUANTITY_MAX: Final = UNITS_PER_BATCH_MAX
"""Pieces one scan of a model's label books in or out at once."""
UNITS_SELECTED_MAX: Final = 500
"""Pieces moved or scrapped at once: as many as one list shows."""
UNDO_WINDOW_SECONDS: Final = 600


def _text(value: str, field_name: str, max_length: int) -> str:
    cleaned = " ".join(value.split())
    if len(cleaned) > max_length:
        raise InvalidFieldError(field_name, "too_long", f"at most {max_length} characters")
    return cleaned


# --- Locations ------------------------------------------------------------------------


class LocationKind(StrEnum):
    SITE = "site"
    SHELF = "shelf"
    COMPARTMENT = "compartment"
    BOX = "box"
    STAGING = "staging"


# Which kind may sit inside which: a box goes into a compartment or straight on a shelf.
_PARENT_KINDS: Final[dict[LocationKind, frozenset[LocationKind | None]]] = {
    LocationKind.SITE: frozenset({None}),
    LocationKind.SHELF: frozenset({LocationKind.SITE}),
    LocationKind.COMPARTMENT: frozenset({LocationKind.SHELF}),
    LocationKind.BOX: frozenset({LocationKind.SHELF, LocationKind.COMPARTMENT}),
    LocationKind.STAGING: frozenset({LocationKind.SITE}),
}
_HOLDS_GOODS: Final = frozenset(
    {LocationKind.SHELF, LocationKind.COMPARTMENT, LocationKind.BOX, LocationKind.STAGING}
)


@dataclass(eq=False, kw_only=True)
class Location:
    """A place in the workshop with a label: ``R02-F04-B12`` on path ``LAGER.R02.F04.B12``."""

    id: UUID
    parent_id: UUID | None
    code: str
    path: str
    kind: LocationKind
    name: str
    created_at: datetime
    updated_at: datetime
    retired_at: datetime | None = None
    """Set when the place was given up (*aufgelöst*): it held goods once, so it stays for
    the history, but it is no longer in the tree, and its code is free again."""

    @classmethod
    def create(
        cls,
        *,
        parent: "Location | None",
        segment: str,
        kind: LocationKind,
        name: str,
        now: datetime,
    ) -> "Location":
        """A new location below ``parent``; a site has none.

        Directly on a site the code is the segment itself (``R02``); further down it is
        the parent's code and the segment (``R02-F04``).
        """
        cleaned = segment.strip().upper()
        if not SEGMENT.fullmatch(cleaned):
            raise InvalidFieldError("segment", "invalid", "1 to 8 letters or digits")
        parent_kind = parent.kind if parent is not None else None
        if parent_kind not in _PARENT_KINDS[kind]:
            raise InvalidFieldError(
                "parent_code", "invalid_parent", f"a {kind} cannot be placed there"
            )
        if parent is None:
            code, path = cleaned, cleaned
        elif parent.kind is LocationKind.SITE:
            code, path = cleaned, f"{parent.path}.{cleaned}"
        else:
            code, path = f"{parent.code}-{cleaned}", f"{parent.path}.{cleaned}"
        return cls(
            id=new_id(),
            parent_id=parent.id if parent is not None else None,
            code=code,
            path=path,
            kind=kind,
            name=_text(name, "name", LOCATION_NAME_MAX_LENGTH),
            created_at=now,
            updated_at=now,
        )

    @property
    def holds_goods(self) -> bool:
        """Whether its kind takes goods; a shelf only while it has no compartments or
        boxes, which :func:`~modellbahn.modules.inventory.application.common.takes_goods`
        checks."""
        return self.kind in _HOLDS_GOODS

    def takes_goods(self, *, has_children: bool) -> bool:
        """Whether goods may go in: by its kind, and a shelf only while it has no Böden."""
        return self.holds_goods and not (self.kind is LocationKind.SHELF and has_children)

    @property
    def depth(self) -> int:
        return self.path.count(".")

    def rename(self, name: str, now: datetime) -> None:
        self.name = _text(name, "name", LOCATION_NAME_MAX_LENGTH)
        self.updated_at = now

    def retire(self, now: datetime) -> None:
        """Give the place up; the history keeps pointing at it."""
        self.retired_at = now
        self.updated_at = now


# --- Units ----------------------------------------------------------------------------


class UnitStatus(StrEnum):
    LABELED = "labeled"
    IN_STOCK = "in_stock"
    ALLOCATED = "allocated"
    PICKED = "picked"
    SHIPPED = "shipped"
    SCRAPPED = "scrapped"


ON_SHELF: Final = frozenset({UnitStatus.IN_STOCK, UnitStatus.ALLOCATED})
"""States in which a unit lies in a location."""
TAKEN: Final = frozenset({UnitStatus.ALLOCATED, UnitStatus.PICKED, UnitStatus.SHIPPED})
"""States in which a unit serves an allocation."""
GONE: Final = frozenset({UnitStatus.SHIPPED, UnitStatus.SCRAPPED})
STORABLE: Final = frozenset({UnitStatus.LABELED, *ON_SHELF})
"""States in which a unit can go into a location: labelled, or lying in another one."""


BELONGS_TO_ORDER: Final = frozenset({UnitStatus.PICKED, UnitStatus.SHIPPED})
"""States in which a unit is being packed or has gone out for an order."""
CORRECTABLE: Final = frozenset({UnitStatus.LABELED, UnitStatus.IN_STOCK})
"""States in which a unit may turn out to be another variant: promised to nobody."""


class ScrapReason(StrEnum):
    """Why a unit left the stock by hand (*Ausbuchen*)."""

    SOLD = "sold"
    """Sold outside the shop: at a fair, in the shop on site, privately."""
    DAMAGED = "damaged"
    MISSING = "missing"
    """Not found when counting (*Fehlt bei Inventur*)."""
    MISTAKE = "mistake"
    """Never existed: recorded or labelled by mistake (labels printed twice)."""


class SaleChannel(StrEnum):
    """Where a piece sold outside the online shop went (*Verkaufskanal*)."""

    FAIR = "fair"
    """At a fair or a market (*Messe*)."""
    STORE = "store"
    """Over the counter on site (*Laden*)."""
    PRIVATE = "private"
    OTHER = "other"


SALE_PRICE_MAX_CENTS: Final = 10_000_000
"""A sanity bound for one piece: 100 000 euros."""


@dataclass(frozen=True, slots=True)
class Sale:
    """What a piece booked out as sold brought in: the channel and the gross price.

    Both may be unknown: pieces sold before they were asked for, or booked out by scan in
    a hurry. A missing price counts at the shop price in the sales report (ADR 0039).
    """

    channel: SaleChannel | None = None
    price_cents: int | None = None

    def __post_init__(self) -> None:
        if self.price_cents is not None and not 0 <= self.price_cents <= SALE_PRICE_MAX_CENTS:
            raise InvalidFieldError(
                "price_cents", "out_of_range", f"between 0 and {SALE_PRICE_MAX_CENTS} cents"
            )


class MovementReason(StrEnum):
    LABEL = "label"
    PUT_AWAY = "put_away"
    MOVE = "move"
    ALLOCATE = "allocate"
    RELEASE = "release"
    PICK = "pick"
    SHIP = "ship"
    SCRAP = "scrap"
    UNDO = "undo"
    RESTORE = "restore"
    """A scrapped unit is booked in again into a location (*Wieder einbuchen*)."""
    CORRECT = "correct"
    """The unit is another variant than its label said; it stays where it lies."""


ORDER_STEPS: Final = frozenset({MovementReason.PICK, MovementReason.SHIP})
"""Movements after which a unit has been part of an order's parcel."""


@dataclass(frozen=True, slots=True)
class Movement:
    """One change of a unit, as the journal keeps it: from which state and place to which."""

    unit_id: UUID
    variant_id: UUID
    reason: MovementReason
    from_status: UnitStatus | None
    to_status: UnitStatus
    from_location_id: UUID | None
    to_location_id: UUID | None
    allocation_id: UUID | None
    """The allocation the unit served before or serves afterwards (allocate, release, pick)."""
    previous_variant_id: UUID | None = None
    """Set by a correction: the variant the unit was recorded as. The journal has no column
    for it; the unit's entry before the correction carries that variant."""


@dataclass(eq=False, kw_only=True)
class Unit:
    """One finished piece with its own code; ``variant_id`` names what it is."""

    id: UUID
    code: str
    variant_id: UUID
    status: UnitStatus
    location_id: UUID | None
    allocation_id: UUID | None
    created_at: datetime
    updated_at: datetime
    scrap_note: str = ""
    scrap_reason: ScrapReason | None = None
    """Why it was taken out by hand; ``None`` for units scrapped before reasons were kept."""
    sale_channel: SaleChannel | None = None
    """Where it was sold, when it was booked out as sold (ADR 0039)."""
    sale_price_cents: int | None = None
    """What it brought in, gross; ``None`` while unknown (the shop price stands in)."""

    @classmethod
    def label(cls, *, variant_id: UUID, code: str, now: datetime) -> tuple["Unit", Movement]:
        """A new unit whose label is about to be printed; it is not in a location yet."""
        unit = cls(
            id=new_id(),
            code=code,
            variant_id=variant_id,
            status=UnitStatus.LABELED,
            location_id=None,
            allocation_id=None,
            created_at=now,
            updated_at=now,
        )
        return unit, unit._movement(
            MovementReason.LABEL, from_status=None, from_location_id=None, allocation_id=None
        )

    @property
    def is_free(self) -> bool:
        """In a location and promised to nobody: what the shop can sell straight away."""
        return self.status is UnitStatus.IN_STOCK

    @property
    def is_storable(self) -> bool:
        """Can go into a location: not picked for packing, not shipped, not scrapped."""
        return self.status in STORABLE

    def put_away(self, location: Location, now: datetime) -> Movement:
        """Into ``location``: a labelled unit is stored, a stored one moves there."""
        if not location.holds_goods:
            raise InvalidUnitStateError(f"a {location.kind} holds no goods")
        if not self.is_storable:
            raise InvalidUnitStateError(f"a unit that is {self.status} cannot be put away")
        if self.location_id == location.id:
            raise InvalidUnitStateError("the unit is already there")
        reason = (
            MovementReason.PUT_AWAY if self.status is UnitStatus.LABELED else MovementReason.MOVE
        )
        before = self._state()
        if self.status is UnitStatus.LABELED:
            self.status = UnitStatus.IN_STOCK
        self.location_id = location.id
        return self._changed(reason, before, self.allocation_id, now)

    def allocate(self, allocation_id: UUID, now: datetime) -> Movement:
        """Reserve the unit for one piece of an order; it stays where it lies."""
        if self.status is not UnitStatus.IN_STOCK:
            raise InvalidUnitStateError(f"a unit that is {self.status} cannot be allocated")
        before = self._state()
        self.status = UnitStatus.ALLOCATED
        self.allocation_id = allocation_id
        return self._changed(MovementReason.ALLOCATE, before, allocation_id, now)

    def release(self, now: datetime) -> Movement:
        """Free the unit from its allocation (order cancelled, or another unit was picked).

        A reserved unit is free stock where it lies; a picked one is in somebody's hands
        and counts as labelled until it is put away again.
        """
        if self.status not in {UnitStatus.ALLOCATED, UnitStatus.PICKED}:
            raise InvalidUnitStateError(f"a unit that is {self.status} cannot be released")
        before = self._state()
        allocation_id = self.allocation_id
        self.status = (
            UnitStatus.IN_STOCK if self.status is UnitStatus.ALLOCATED else UnitStatus.LABELED
        )
        self.allocation_id = None
        return self._changed(MovementReason.RELEASE, before, allocation_id, now)

    def pick(self, now: datetime) -> Movement:
        """Take the reserved unit off the shelf for packing."""
        if self.status is not UnitStatus.ALLOCATED:
            raise InvalidUnitStateError(f"a unit that is {self.status} cannot be picked")
        before = self._state()
        self.status = UnitStatus.PICKED
        self.location_id = None
        return self._changed(MovementReason.PICK, before, self.allocation_id, now)

    def ship(self, now: datetime) -> Movement:
        if self.status is not UnitStatus.PICKED:
            raise InvalidUnitStateError(f"a unit that is {self.status} cannot be shipped")
        before = self._state()
        self.status = UnitStatus.SHIPPED
        return self._changed(MovementReason.SHIP, before, self.allocation_id, now)

    def scrap(
        self,
        note: str,
        now: datetime,
        reason: ScrapReason | None = None,
        sale: Sale | None = None,
    ) -> Movement:
        """Sold elsewhere, broken or lost: the unit leaves the stock; an allocation it
        served is open again. ``sale`` counts only for a unit sold; other reasons drop it."""
        if self.status in GONE:
            raise InvalidUnitStateError(f"a unit that is {self.status} cannot be scrapped")
        before = self._state()
        allocation_id = self.allocation_id
        self.scrap_note = _text(note, "note", SCRAP_NOTE_MAX_LENGTH)
        self.scrap_reason = reason
        self._set_sale(sale if reason is ScrapReason.SOLD else None)
        self.status = UnitStatus.SCRAPPED
        self.location_id = None
        self.allocation_id = None
        return self._changed(MovementReason.SCRAP, before, allocation_id, now)

    def restore(self, location: Location, now: datetime) -> Movement:
        """Back into ``location`` after it was scrapped by mistake or turned up again
        (*Wieder einbuchen*): free stock there, without the reason and note of the scrap."""
        if not location.holds_goods:
            raise InvalidUnitStateError(f"a {location.kind} holds no goods")
        if self.status is not UnitStatus.SCRAPPED:
            raise InvalidUnitStateError(f"a unit that is {self.status} cannot be restored")
        before = self._state()
        self.status = UnitStatus.IN_STOCK
        self.location_id = location.id
        self.scrap_note = ""
        self.scrap_reason = None
        self._set_sale(None)
        return self._changed(MovementReason.RESTORE, before, None, now)

    def is_correctable(self, history: Collection[MovementReason]) -> bool:
        """Whether the unit may still turn out to be another variant: labelled or free in
        stock, and never picked or shipped (``history``: the reasons of its journal)."""
        return (
            self.status in CORRECTABLE
            and self.allocation_id is None
            and not ORDER_STEPS.intersection(history)
        )

    def correct(
        self, variant_id: UUID, now: datetime, *, history: Collection[MovementReason]
    ) -> Movement:
        """The label named the wrong variant: the piece is ``variant_id`` (*Ausführung
        ändern*). It stays where it lies; its label has to be printed again, since the EAN
        on it is the variant's. Refused for a unit an order has had its hands on."""
        if not self.is_correctable(history):
            raise UnitNotCorrectableError(self.code, self.status.value)
        if variant_id == self.variant_id:
            raise InvalidFieldError("variant_id", "unchanged", "the unit is of this variant")
        before = self._state()
        previous = self.variant_id
        self.variant_id = variant_id
        movement = self._changed(MovementReason.CORRECT, before, None, now)
        return replace(movement, previous_variant_id=previous)

    def is_in(self, movement: Movement) -> bool:
        """True if the unit is still exactly where ``movement`` left it."""
        expected_allocation = movement.allocation_id if movement.to_status in TAKEN else None
        return (
            self.status is movement.to_status
            and self.location_id == movement.to_location_id
            and self.allocation_id == expected_allocation
        )

    def revert(self, movement: Movement, now: datetime) -> Movement:
        """Book ``movement`` backwards (undoing a scan); the unit must not have moved on."""
        if movement.from_status is None or not self.is_in(movement):
            raise InvalidUnitStateError("the unit has changed since")
        before = self._state()
        self.status = movement.from_status
        self.location_id = movement.from_location_id
        self.allocation_id = movement.allocation_id if movement.from_status in TAKEN else None
        if movement.reason is MovementReason.SCRAP:
            self.scrap_note = ""
            self.scrap_reason = None
            self._set_sale(None)
        return self._changed(MovementReason.UNDO, before, movement.allocation_id, now)

    def record_sale(self, sale: Sale, now: datetime) -> None:
        """Enter or correct the channel and price of a unit booked out as sold, afterwards
        (the report's *Nachtragen*). Not a movement: the unit stays where it is."""
        if self.status is not UnitStatus.SCRAPPED or self.scrap_reason is not ScrapReason.SOLD:
            raise InvalidUnitStateError("only a unit booked out as sold has a sale")
        self._set_sale(sale)
        self.updated_at = now

    def _set_sale(self, sale: Sale | None) -> None:
        self.sale_channel = sale.channel if sale else None
        self.sale_price_cents = sale.price_cents if sale else None

    def _state(self) -> tuple[UnitStatus, UUID | None]:
        return self.status, self.location_id

    def _changed(
        self,
        reason: MovementReason,
        before: tuple[UnitStatus, UUID | None],
        allocation_id: UUID | None,
        now: datetime,
    ) -> Movement:
        self.updated_at = now
        from_status, from_location_id = before
        return self._movement(
            reason,
            from_status=from_status,
            from_location_id=from_location_id,
            allocation_id=allocation_id,
        )

    def _movement(
        self,
        reason: MovementReason,
        *,
        from_status: UnitStatus | None,
        from_location_id: UUID | None,
        allocation_id: UUID | None,
    ) -> Movement:
        return Movement(
            unit_id=self.id,
            variant_id=self.variant_id,
            reason=reason,
            from_status=from_status,
            to_status=self.status,
            from_location_id=from_location_id,
            to_location_id=self.location_id,
            allocation_id=allocation_id,
        )


def units_to_move(
    units: Sequence[Unit], location: Location, *, missing: Collection[UUID] = ()
) -> list[Unit]:
    """The units that still have to go into ``location`` for all of them to lie there.

    Moving several units is all or nothing: if any of them cannot go into a location
    (picked, shipped, scrapped) or is ``missing``, none moves, and the error names them
    all. Units already there are left out, so asking twice moves nothing twice.
    """
    if not location.holds_goods:
        raise InvalidUnitStateError(f"a {location.kind} holds no goods")
    refused = {unit.code: unit.status.value for unit in units if not unit.is_storable}
    if refused or missing:
        raise UnitsNotMovableError(refused, missing)
    return [unit for unit in units if unit.location_id != location.id]


def units_to_scrap(units: Sequence[Unit], *, missing: Collection[UUID] = ()) -> list[Unit]:
    """The units that still have to leave the stock when several are taken out by hand.

    A unit picked or shipped for an order is the order's business (it is scrapped on its
    own page, where the order gets another one); if any is among them, or ``missing``,
    none goes. Units scrapped already are left out, so asking twice books nothing twice.
    """
    refused = {unit.code: unit.status.value for unit in units if unit.status in BELONGS_TO_ORDER}
    if refused or missing:
        raise UnitsNotScrappableError(refused, missing)
    return [unit for unit in units if unit.status is not UnitStatus.SCRAPPED]


def units_to_restore(
    units: Sequence[Unit], location: Location, *, missing: Collection[UUID] = ()
) -> list[Unit]:
    """The scrapped units that go back into ``location`` when several are booked in again.

    All or nothing: a unit that is not scrapped, or one that is ``missing``, refuses the
    request. Units lying in ``location`` already (booked in by a request whose answer
    got lost) are left out, so asking twice books nothing twice.
    """
    if not location.holds_goods:
        raise InvalidUnitStateError(f"a {location.kind} holds no goods")
    refused = {
        unit.code: unit.status.value
        for unit in units
        if unit.status is not UnitStatus.SCRAPPED and unit.location_id != location.id
    }
    if refused or missing:
        raise UnitsNotRestorableError(refused, missing)
    return [unit for unit in units if unit.status is UnitStatus.SCRAPPED]


# --- Allocations ----------------------------------------------------------------------


class AllocationStatus(StrEnum):
    OPEN = "open"
    SHIPPED = "shipped"
    RELEASED = "released"


@dataclass(eq=False, kw_only=True)
class Allocation:
    """One piece of an order line that the workshop owes.

    Whether it is backordered, reserved or picked follows from the unit pointing to it;
    the allocation itself only knows whether it is still open.
    """

    id: UUID
    order_id: UUID
    order_line_id: UUID
    variant_id: UUID
    piece: int
    """Which piece of the line (0, 1, 2 …), so that a line of three has three allocations."""
    status: AllocationStatus
    created_at: datetime
    updated_at: datetime

    @classmethod
    def open(
        cls, *, order_id: UUID, order_line_id: UUID, variant_id: UUID, piece: int, now: datetime
    ) -> "Allocation":
        return cls(
            id=new_id(),
            order_id=order_id,
            order_line_id=order_line_id,
            variant_id=variant_id,
            piece=piece,
            status=AllocationStatus.OPEN,
            created_at=now,
            updated_at=now,
        )

    def ship(self, now: datetime) -> None:
        if self.status is AllocationStatus.OPEN:
            self.status = AllocationStatus.SHIPPED
            self.updated_at = now

    def release(self, now: datetime) -> None:
        if self.status is AllocationStatus.OPEN:
            self.status = AllocationStatus.RELEASED
            self.updated_at = now


# --- Journal --------------------------------------------------------------------------


@dataclass(eq=False, kw_only=True)
class LedgerEntry:
    """A movement as booked: who, when, through which scan, possibly undoing another entry."""

    id: int | None
    unit_id: UUID
    variant_id: UUID
    reason: MovementReason
    from_status: UnitStatus | None
    to_status: UnitStatus
    from_location_id: UUID | None
    to_location_id: UUID | None
    allocation_id: UUID | None
    scan_id: UUID | None
    staff_id: UUID | None
    reverses_id: int | None
    occurred_at: datetime

    @classmethod
    def book(
        cls,
        movement: Movement,
        *,
        scan_id: UUID | None,
        staff_id: UUID | None,
        now: datetime,
        reverses_id: int | None = None,
    ) -> "LedgerEntry":
        return cls(
            id=None,
            unit_id=movement.unit_id,
            variant_id=movement.variant_id,
            reason=movement.reason,
            from_status=movement.from_status,
            to_status=movement.to_status,
            from_location_id=movement.from_location_id,
            to_location_id=movement.to_location_id,
            allocation_id=movement.allocation_id,
            scan_id=scan_id,
            staff_id=staff_id,
            reverses_id=reverses_id,
            occurred_at=now,
        )

    def movement(self) -> Movement:
        return Movement(
            unit_id=self.unit_id,
            variant_id=self.variant_id,
            reason=self.reason,
            from_status=self.from_status,
            to_status=self.to_status,
            from_location_id=self.from_location_id,
            to_location_id=self.to_location_id,
            allocation_id=self.allocation_id,
        )


# --- Scans ----------------------------------------------------------------------------


class ScanMode(StrEnum):
    PUT_AWAY = "put_away"
    PICK = "pick"
    LOOKUP = "lookup"
    SCRAP = "scrap"
    """Book free pieces out with a reason (*Ausbuchen*), sold by default."""


class ScanOutcome(StrEnum):
    APPLIED = "applied"
    """Something was booked; the scan can be undone for a while."""
    SELECTED = "selected"
    """The scan chose the context (the location to put away into); nothing booked."""
    INFO = "info"
    """Looked up, nothing booked."""
    REJECTED = "rejected"
    """Known code, but wrong here (wrong article, wrong state); nothing booked."""
    UNKNOWN = "unknown"
    """No unit, location or variant has this code."""


@dataclass(eq=False, kw_only=True)
class Scan:
    """A scan as received, with the answer given; a repeat of the same id gets that answer.

    The id comes from the device, so a scan sent again after a lost connection is
    recognised instead of booked twice.
    """

    id: UUID
    staff_id: UUID
    mode: ScanMode
    raw: str
    source: str
    context: dict[str, str]
    outcome: ScanOutcome
    response: JsonObject
    created_at: datetime
    undone_at: datetime | None = None
    quantity: int = 1
    """Pieces the scanned model label stood for (putting away, booking out)."""

    def matches(
        self, *, mode: ScanMode, raw: str, context: dict[str, str], quantity: int = 1
    ) -> bool:
        """True if a repeated request is the same scan (not a reused id)."""
        return (
            self.mode is mode
            and self.raw == raw
            and self.context == context
            and self.quantity == quantity
        )

    def can_undo(self, now: datetime) -> bool:
        return (
            self.outcome is ScanOutcome.APPLIED
            and self.undone_at is None
            and (now - self.created_at).total_seconds() <= UNDO_WINDOW_SECONDS
        )

    def mark_undone(self, now: datetime) -> None:
        self.undone_at = now
