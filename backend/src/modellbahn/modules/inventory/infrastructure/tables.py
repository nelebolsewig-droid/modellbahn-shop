"""SQLAlchemy Core tables of the ``inventory`` schema.

They mirror migrations ``0005_inventory`` and ``0011_part_stock`` (with the later
changes of ``0017``, ``0018`` and ``0019``) exactly, including constraint names;
``tests/integration/test_migrations.py`` compares both.

Units refer to catalogue variants with a ``RESTRICT`` key: a variant that has ever had a
unit keeps existing (it can be deactivated). Allocations refer to the order, the
aggregate root, and name the order line and variant without a key, like sales does.
The parts store refers to the manufacturing module's parts the same way, and a receipt
to the line of the plate its parts came off.
"""

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    PrimaryKeyConstraint,
    SmallInteger,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

from modellbahn.modules.catalog.contracts.variants import VARIANT_REFERENCE
from modellbahn.modules.identity.contracts.accounts import ACCOUNT_REFERENCE
from modellbahn.modules.inventory.domain.model import (
    SCAN_QUANTITY_MAX,
    AllocationStatus,
    LocationKind,
    MovementReason,
    SaleChannel,
    ScanMode,
    ScanOutcome,
    ScrapReason,
    UnitStatus,
)
from modellbahn.modules.inventory.domain.parts import PartMovementReason
from modellbahn.modules.inventory.domain.till import TillLineState, TillPayment
from modellbahn.modules.manufacturing.contracts.parts import (
    PART_REFERENCE,
    PRINT_JOB_LINE_REFERENCE,
)
from modellbahn.modules.sales.contracts.orders import ORDER_REFERENCE
from modellbahn.platform.db import Ltree, StrEnumType, metadata

SCHEMA = "inventory"

_UNIT_STATUSES = "'labeled', 'in_stock', 'allocated', 'picked', 'shipped', 'scrapped'"
_SCRAP_REASONS = "'sold', 'damaged', 'missing', 'mistake'"
_SALE_CHANNELS = "'fair', 'store', 'private', 'other'"

locations = Table(
    "locations",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("parent_id", Uuid, ForeignKey("inventory.locations.id", ondelete="RESTRICT")),
    # Printed on the label: unique among the places in use, upper case, never changed.
    Column("code", Text, nullable=False),
    Column("path", Ltree, nullable=False),
    Column("kind", StrEnumType(LocationKind), nullable=False),
    Column("name", Text, nullable=False, server_default=text("''")),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    # Given up (aufgelöst): kept for the history, its code and path free for new places.
    Column("retired_at", DateTime(timezone=True)),
    CheckConstraint("kind IN ('site', 'shelf', 'compartment', 'box', 'staging')", name="kind"),
    CheckConstraint("code ~ '^[A-Z0-9]{1,8}(-[A-Z0-9]{1,8}){0,4}$'", name="code_format"),
    # Only a site stands on its own; everything else lies somewhere.
    CheckConstraint("(kind = 'site') = (parent_id IS NULL)", name="site_is_root"),
    Index("locations_path_idx", "path", postgresql_using="gist"),
    Index("locations_parent_idx", "parent_id"),
    Index(
        "locations_code_key",
        "code",
        unique=True,
        postgresql_where=text("retired_at IS NULL"),
    ),
    Index(
        "locations_path_key",
        "path",
        unique=True,
        postgresql_where=text("retired_at IS NULL"),
    ),
    schema=SCHEMA,
)

allocations = Table(
    "allocations",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("order_id", Uuid, ForeignKey(ORDER_REFERENCE, ondelete="RESTRICT"), nullable=False),
    Column("order_line_id", Uuid, nullable=False),
    Column("variant_id", Uuid, nullable=False),
    Column("piece", SmallInteger, nullable=False),
    Column("status", StrEnumType(AllocationStatus), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("status IN ('open', 'shipped', 'released')", name="status"),
    CheckConstraint("piece >= 0", name="piece_non_negative"),
    UniqueConstraint("order_line_id", "piece"),
    Index("allocations_order_idx", "order_id"),
    # Backorders are served first come, first served.
    Index(
        "allocations_open_idx",
        "variant_id",
        "created_at",
        postgresql_where=text("status = 'open'"),
    ),
    schema=SCHEMA,
)

units = Table(
    "units",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("code", Text, nullable=False, unique=True),
    Column("variant_id", Uuid, ForeignKey(VARIANT_REFERENCE, ondelete="RESTRICT"), nullable=False),
    Column("status", StrEnumType(UnitStatus), nullable=False),
    Column("location_id", Uuid, ForeignKey(locations.c.id, ondelete="RESTRICT")),
    Column("allocation_id", Uuid, ForeignKey(allocations.c.id, ondelete="RESTRICT")),
    Column("scrap_note", Text, nullable=False, server_default=text("''")),
    Column("scrap_reason", StrEnumType(ScrapReason)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    # Sold outside the online shop: where, and for how much (ADR 0039).
    Column("sale_channel", StrEnumType(SaleChannel)),
    Column("sale_price_cents", Integer),
    CheckConstraint(f"status IN ({_UNIT_STATUSES})", name="status"),
    CheckConstraint(f"scrap_reason IN ({_SCRAP_REASONS})", name="scrap_reason"),
    CheckConstraint(
        "scrap_reason IS NULL OR status = 'scrapped'", name="scrap_reason_when_scrapped"
    ),
    CheckConstraint(f"sale_channel IN ({_SALE_CHANNELS})", name="sale_channel"),
    CheckConstraint("sale_price_cents BETWEEN 0 AND 10000000", name="sale_price_range"),
    CheckConstraint(
        "(sale_channel IS NULL AND sale_price_cents IS NULL) OR scrap_reason = 'sold'",
        name="sale_when_sold",
    ),
    # Crockford Base32: no I, L, O or U.
    CheckConstraint("code ~ '^[0-9A-HJKMNP-TV-Z]{10}$'", name="code_format"),
    CheckConstraint(
        "(status IN ('in_stock', 'allocated')) = (location_id IS NOT NULL)", name="on_shelf"
    ),
    CheckConstraint(
        "(status IN ('allocated', 'picked', 'shipped')) = (allocation_id IS NOT NULL)",
        name="serves_allocation",
    ),
    # One unit per allocation, checked at commit: handing an allocation from one unit to
    # another (picking a different piece of the same article) is a single step.
    UniqueConstraint("allocation_id", deferrable=True, initially="DEFERRED"),
    Index("units_variant_status_idx", "variant_id", "status", "created_at"),
    Index("units_location_idx", "location_id", postgresql_where=text("location_id IS NOT NULL")),
    schema=SCHEMA,
)

scans = Table(
    "scans",
    metadata,
    # Generated by the device: a scan sent again is recognised by it.
    Column("id", Uuid, primary_key=True),
    Column("staff_id", Uuid, ForeignKey(ACCOUNT_REFERENCE, ondelete="RESTRICT"), nullable=False),
    Column("mode", StrEnumType(ScanMode), nullable=False),
    Column("raw", Text, nullable=False),
    Column("source", Text, nullable=False),
    Column("context", JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    Column("outcome", StrEnumType(ScanOutcome), nullable=False),
    # The answer given; a repeated request gets it again without booking anything.
    Column("response", JSONB, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("undone_at", DateTime(timezone=True)),
    # Pieces the scanned model label stood for (putting away, booking out).
    Column("quantity", SmallInteger, nullable=False, server_default=text("1")),
    CheckConstraint("mode IN ('put_away', 'pick', 'lookup', 'scrap')", name="mode"),
    CheckConstraint(f"quantity BETWEEN 1 AND {SCAN_QUANTITY_MAX}", name="quantity_range"),
    CheckConstraint(
        "outcome IN ('applied', 'selected', 'info', 'rejected', 'unknown')", name="outcome"
    ),
    CheckConstraint("source IN ('camera', 'scanner', 'keyboard')", name="source"),
    CheckConstraint("length(raw) BETWEEN 1 AND 300", name="raw_length"),
    CheckConstraint("undone_at IS NULL OR outcome = 'applied'", name="undo_needs_booking"),
    Index("scans_staff_idx", "staff_id", "created_at"),
    schema=SCHEMA,
)

stock_ledger = Table(
    "stock_ledger",
    metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("unit_id", Uuid, ForeignKey(units.c.id, ondelete="RESTRICT"), nullable=False),
    Column("variant_id", Uuid, nullable=False),
    Column("reason", StrEnumType(MovementReason), nullable=False),
    Column("from_status", StrEnumType(UnitStatus)),
    Column("to_status", StrEnumType(UnitStatus), nullable=False),
    Column("from_location_id", Uuid, ForeignKey(locations.c.id, ondelete="RESTRICT")),
    Column("to_location_id", Uuid, ForeignKey(locations.c.id, ondelete="RESTRICT")),
    Column("allocation_id", Uuid, ForeignKey(allocations.c.id, ondelete="RESTRICT")),
    Column("scan_id", Uuid, ForeignKey(scans.c.id, ondelete="RESTRICT")),
    Column("staff_id", Uuid, ForeignKey(ACCOUNT_REFERENCE, ondelete="RESTRICT")),
    # An undo books the movement backwards and names the entry it reverses, once.
    Column(
        "reverses_id",
        BigInteger,
        ForeignKey("inventory.stock_ledger.id", ondelete="RESTRICT"),
        unique=True,
    ),
    Column("occurred_at", DateTime(timezone=True), nullable=False),
    CheckConstraint(
        "reason IN ('label', 'put_away', 'move', 'allocate', 'release', 'pick', 'ship', "
        "'scrap', 'undo', 'restore', 'correct')",
        name="reason",
    ),
    CheckConstraint(
        f"(from_status IS NULL OR from_status IN ({_UNIT_STATUSES})) "
        f"AND to_status IN ({_UNIT_STATUSES})",
        name="statuses",
    ),
    # Only labelling starts a unit's history; every later entry knows where it came from.
    CheckConstraint("(reason = 'label') = (from_status IS NULL)", name="label_starts"),
    CheckConstraint("(reason = 'undo') = (reverses_id IS NOT NULL)", name="undo_reverses"),
    Index("stock_ledger_unit_idx", "unit_id", "id"),
    Index("stock_ledger_scan_idx", "scan_id", postgresql_where=text("scan_id IS NOT NULL")),
    schema=SCHEMA,
)


# --- Parts store ----------------------------------------------------------------------

part_stock = Table(
    "part_stock",
    metadata,
    Column("part_id", Uuid, ForeignKey(PART_REFERENCE, ondelete="RESTRICT"), nullable=False),
    Column("location_id", Uuid, ForeignKey(locations.c.id, ondelete="RESTRICT"), nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    PrimaryKeyConstraint("part_id", "location_id"),
    # An emptied box keeps its row at 0 until something goes in again.
    CheckConstraint("quantity >= 0", name="quantity_non_negative"),
    Index("part_stock_location_idx", "location_id"),
    schema=SCHEMA,
)

part_receipts = Table(
    "part_receipts",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("print_job_id", Uuid, nullable=False),
    Column("part_id", Uuid, nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("stored", Integer, nullable=False, server_default=text("0")),
    Column("written_off", Integer, nullable=False, server_default=text("0")),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    # The parts came off a line of that plate; a plate yields one receipt per part.
    ForeignKeyConstraint(
        ["print_job_id", "part_id"], list(PRINT_JOB_LINE_REFERENCE), ondelete="RESTRICT"
    ),
    UniqueConstraint("print_job_id", "part_id"),
    CheckConstraint("quantity > 0", name="quantity_positive"),
    CheckConstraint("stored >= 0 AND written_off >= 0", name="counts_non_negative"),
    # Never more parts stored and written off than came off the plate.
    CheckConstraint("stored + written_off <= quantity", name="counts_within_quantity"),
    # The receiving area: what still waits for a box, first come first served.
    Index(
        "part_receipts_open_idx",
        "part_id",
        "created_at",
        postgresql_where=text("stored + written_off < quantity"),
    ),
    schema=SCHEMA,
)

part_ledger = Table(
    "part_ledger",
    metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("part_id", Uuid, ForeignKey(PART_REFERENCE, ondelete="RESTRICT"), nullable=False),
    Column("reason", StrEnumType(PartMovementReason), nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("from_location_id", Uuid, ForeignKey(locations.c.id, ondelete="RESTRICT")),
    Column("to_location_id", Uuid, ForeignKey(locations.c.id, ondelete="RESTRICT")),
    Column("receipt_id", Uuid, ForeignKey(part_receipts.c.id, ondelete="RESTRICT")),
    # The unit an assembly made: every kit knows the boxes its parts came from.
    Column("unit_id", Uuid, ForeignKey(units.c.id, ondelete="RESTRICT")),
    Column("note", Text, nullable=False, server_default=text("''")),
    Column("scan_id", Uuid, ForeignKey(scans.c.id, ondelete="RESTRICT")),
    Column("staff_id", Uuid, ForeignKey(ACCOUNT_REFERENCE, ondelete="RESTRICT")),
    Column(
        "reverses_id",
        BigInteger,
        ForeignKey("inventory.part_ledger.id", ondelete="RESTRICT"),
        unique=True,
    ),
    Column("occurred_at", DateTime(timezone=True), nullable=False),
    CheckConstraint(
        "reason IN ('receive', 'assemble', 'count', 'write_off', 'undo')", name="reason"
    ),
    CheckConstraint("quantity > 0", name="quantity_positive"),
    # Where each kind of movement comes from and goes to.
    CheckConstraint(
        "CASE reason "
        "WHEN 'receive' THEN receipt_id IS NOT NULL "
        "AND from_location_id IS NULL AND to_location_id IS NOT NULL "
        "WHEN 'assemble' THEN unit_id IS NOT NULL "
        "AND from_location_id IS NOT NULL AND to_location_id IS NULL "
        "WHEN 'count' THEN (from_location_id IS NULL) <> (to_location_id IS NULL) "
        "WHEN 'write_off' THEN receipt_id IS NOT NULL "
        "AND from_location_id IS NULL AND to_location_id IS NULL "
        "ELSE from_location_id IS DISTINCT FROM to_location_id END",
        name="shape",
    ),
    CheckConstraint("unit_id IS NULL OR reason = 'assemble'", name="unit_for_assembly"),
    CheckConstraint("(reason = 'undo') = (reverses_id IS NOT NULL)", name="undo_reverses"),
    Index("part_ledger_part_idx", "part_id", "id"),
    Index("part_ledger_unit_idx", "unit_id", postgresql_where=text("unit_id IS NOT NULL")),
    Index("part_ledger_scan_idx", "scan_id", postgresql_where=text("scan_id IS NOT NULL")),
    schema=SCHEMA,
)


# --- Till (ADR 0041) --------------------------------------------------------------------

_TILL_STATES = "'booked', 'unassigned', 'custom', 'short', 'ignored', 'done'"

till_state = Table(
    "till_state",
    metadata,
    # One row: where fetching the till's sales stands.
    Column("id", SmallInteger, primary_key=True),
    Column("since", DateTime(timezone=True), nullable=False),
    Column("last_sync_at", DateTime(timezone=True)),
    Column("last_error", Text, nullable=False, server_default=text("''")),
    CheckConstraint("id = 1", name="single_row"),
    schema=SCHEMA,
)

till_items = Table(
    "till_items",
    metadata,
    # A name in the SumUp app (matched without case and spacing) and the variant it sells.
    Column("key", Text, primary_key=True),
    Column("name", Text, nullable=False),
    Column("variant_id", Uuid, ForeignKey(VARIANT_REFERENCE, ondelete="RESTRICT")),
    Column("ignored", Boolean, nullable=False, server_default=text("false")),
    Column("assigned_by", Uuid, ForeignKey(ACCOUNT_REFERENCE, ondelete="SET NULL")),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("NOT (ignored AND variant_id IS NOT NULL)", name="variant_or_ignored"),
    schema=SCHEMA,
)

till_lines = Table(
    "till_lines",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("transaction_code", Text, nullable=False),
    Column("position", SmallInteger, nullable=False),
    Column("sold_at", DateTime(timezone=True), nullable=False),
    Column("payment", StrEnumType(TillPayment), nullable=False),
    Column("name", Text, nullable=False),
    Column("key", Text, nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("unit_price_cents", Integer, nullable=False),
    Column("booked", Integer, nullable=False, server_default=text("0")),
    Column("state", StrEnumType(TillLineState), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("transaction_code", "position"),
    CheckConstraint("payment IN ('card', 'cash')", name="payment"),
    CheckConstraint(f"state IN ({_TILL_STATES})", name="state"),
    CheckConstraint("quantity BETWEEN 1 AND 999", name="quantity_range"),
    CheckConstraint("unit_price_cents >= 0", name="price_not_negative"),
    CheckConstraint("booked BETWEEN 0 AND quantity", name="booked_range"),
    Index(
        "till_lines_open_idx",
        "key",
        postgresql_where=text("state IN ('unassigned', 'custom', 'short')"),
    ),
    Index("till_lines_sold_at_idx", "sold_at"),
    schema=SCHEMA,
)
