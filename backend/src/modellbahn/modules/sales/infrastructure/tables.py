"""SQLAlchemy Core tables of the ``sales`` schema.

They mirror migration ``0003_sales`` exactly, including constraint names;
``tests/integration/test_migrations.py`` compares both.

Cart and order lines name catalogue variants without a foreign key: a variant is not an
aggregate root (KONZEPT §3.1), and an order line keeps what it needs as a frozen copy.
Orders and address books refer to customer accounts by ``(id, kind)``, so only customer
accounts qualify.
"""

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    PrimaryKeyConstraint,
    Sequence,
    SmallInteger,
    Table,
    Text,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import CITEXT, ExcludeConstraint

from modellbahn.modules.identity.contracts.accounts import CUSTOMER_KIND, CUSTOMER_REFERENCE
from modellbahn.modules.sales.domain.invoices import InvoiceKind
from modellbahn.modules.sales.domain.labels import LabelStatus, ShippingProduct
from modellbahn.modules.sales.domain.model import (
    CancelReason,
    OrderStatus,
    PaymentStatus,
    SalesChannel,
)
from modellbahn.modules.sales.domain.replacements import ReplacementReason
from modellbahn.platform.db import StrEnumType, metadata

SCHEMA = "sales"

# The serial part of the order numbers (MB-2026-00042).
order_number_seq = Sequence("order_number_seq", schema=SCHEMA, metadata=metadata)

carts = Table(
    "carts",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("expires_at > updated_at", name="expires_after_update"),
    Index("carts_expires_idx", "expires_at"),
    schema=SCHEMA,
)

cart_lines = Table(
    "cart_lines",
    metadata,
    Column("cart_id", Uuid, ForeignKey(carts.c.id, ondelete="CASCADE"), nullable=False),
    Column("variant_id", Uuid, nullable=False),
    Column("quantity", SmallInteger, nullable=False),
    Column("added_at", DateTime(timezone=True), nullable=False),
    PrimaryKeyConstraint("cart_id", "variant_id"),
    CheckConstraint("quantity BETWEEN 1 AND 99", name="quantity_range"),
    schema=SCHEMA,
)

orders = Table(
    "orders",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("number", Text, nullable=False, unique=True),
    # The status link of guests; long and random, so it cannot be guessed.
    Column("public_token", Text, nullable=False, unique=True),
    Column("status", StrEnumType(OrderStatus), nullable=False),
    Column("customer_account_id", Uuid),
    Column("customer_kind", Text, nullable=False, server_default=text(f"'{CUSTOMER_KIND}'")),
    Column("email", CITEXT, nullable=False),
    Column("ship_recipient", Text, nullable=False),
    Column("ship_street", Text, nullable=False),
    Column("ship_postal_code", Text, nullable=False),
    Column("ship_city", Text, nullable=False),
    Column("ship_country", CHAR(2), nullable=False),
    Column("subtotal_cents", Integer, nullable=False),
    Column("shipping_cents", Integer, nullable=False),
    Column("total_cents", Integer, nullable=False),
    Column("tax_cents", Integer, nullable=False),
    # Idempotency-Key of the checkout and a hash of its request (see application.checkout).
    Column("checkout_key", Uuid, nullable=False, unique=True),
    Column("checkout_fingerprint", CHAR(64), nullable=False),
    Column("placed_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("paid_at", DateTime(timezone=True)),
    Column("shipped_at", DateTime(timezone=True)),
    Column("cancelled_at", DateTime(timezone=True)),
    Column("cancel_reason", StrEnumType(CancelReason)),
    Column("cancel_note", Text, nullable=False, server_default=text("''")),
    Column("carrier", Text, nullable=False, server_default=text("''")),
    Column("tracking_number", Text, nullable=False, server_default=text("''")),
    # Where the order came from; a marketplace order carries the marketplace's number.
    Column("channel", StrEnumType(SalesChannel), nullable=False, server_default=text("'shop'")),
    Column("external_ref", Text),
    # The lead time the checkout showed when some pieces are made for the customer.
    Column("lead_time_min_weeks", SmallInteger),
    Column("lead_time_max_weeks", SmallInteger),
    # When the first plate for one of its pieces went on a printer (ADR 0034).
    Column("making_started_at", DateTime(timezone=True)),
    # When the staff pressed „Lackierung & Montage“ (ADR 0046).
    Column("finishing_started_at", DateTime(timezone=True)),
    Column("payment_reminded_at", DateTime(timezone=True)),
    # Placed by the customer on the fair's iPad (ADR 0058).
    Column("taken_at_fair", Boolean, nullable=False, server_default=text("false")),
    # Taken by the staff on the phone or from WhatsApp (ADR 0060).
    Column("taken_via", Text),
    Column("contact_phone", Text, nullable=False, server_default=text("''")),
    CheckConstraint("taken_via IN ('phone', 'whatsapp')", name="taken_via"),
    CheckConstraint("status IN ('pending_payment', 'paid', 'shipped', 'cancelled')", name="status"),
    CheckConstraint(
        "(lead_time_min_weeks IS NULL) = (lead_time_max_weeks IS NULL)", name="lead_time_pair"
    ),
    CheckConstraint(
        "lead_time_min_weeks IS NULL OR (lead_time_min_weeks BETWEEN 1 AND 52 "
        "AND lead_time_max_weeks BETWEEN lead_time_min_weeks AND 52)",
        name="lead_time_range",
    ),
    CheckConstraint("channel IN ('shop', 'ebay')", name="channel"),
    CheckConstraint("(channel = 'shop') = (external_ref IS NULL)", name="external_ref"),
    CheckConstraint("number ~ '^MB-[0-9]{4}-[0-9]{5,}$'", name="number_format"),
    CheckConstraint(f"customer_kind = '{CUSTOMER_KIND}'", name="customer_kind"),
    CheckConstraint("ship_country ~ '^[A-Z]{2}$'", name="ship_country_format"),
    CheckConstraint(
        "subtotal_cents >= 0 AND shipping_cents >= 0 AND tax_cents >= 0",
        name="amounts_non_negative",
    ),
    CheckConstraint("total_cents = subtotal_cents + shipping_cents", name="total_is_sum"),
    CheckConstraint("tax_cents <= total_cents", name="tax_within_total"),
    CheckConstraint("checkout_fingerprint ~ '^[0-9a-f]{64}$'", name="checkout_fingerprint_format"),
    # Each state carries the time it was reached, and only then.
    CheckConstraint(
        "status NOT IN ('paid', 'shipped') OR paid_at IS NOT NULL", name="paid_has_time"
    ),
    CheckConstraint("(status = 'shipped') = (shipped_at IS NOT NULL)", name="shipped_at"),
    CheckConstraint(
        "(status = 'cancelled') = (cancelled_at IS NOT NULL AND cancel_reason IS NOT NULL)",
        name="cancelled_at",
    ),
    CheckConstraint(
        "cancel_reason IS NULL OR "
        "cancel_reason IN ('payment_timeout', 'by_shop', 'by_marketplace', 'withdrawn')",
        name="cancel_reason",
    ),
    ForeignKeyConstraint(
        ["customer_account_id", "customer_kind"], list(CUSTOMER_REFERENCE), ondelete="RESTRICT"
    ),
    Index(
        "orders_customer_idx",
        "customer_account_id",
        "placed_at",
        postgresql_where=text("customer_account_id IS NOT NULL"),
    ),
    # Adoption looks up guest orders by address.
    Index("orders_guest_email_idx", "email", postgresql_where=text("customer_account_id IS NULL")),
    Index("orders_placed_idx", "placed_at", "id"),
    # One order per marketplace sale.
    Index(
        "orders_external_ref_idx",
        "channel",
        "external_ref",
        unique=True,
        postgresql_where=text("external_ref IS NOT NULL"),
    ),
    # The periodic job looks for orders whose payment is overdue.
    Index("orders_pending_idx", "placed_at", postgresql_where=text("status = 'pending_payment'")),
    schema=SCHEMA,
)

# One row per day the morning mail went out (ADR 0034): several workers send it once.
daily_digests = Table(
    "daily_digests",
    metadata,
    Column("day", Date, primary_key=True),
    Column("sent_at", DateTime(timezone=True), nullable=False),
    schema=SCHEMA,
)

order_lines = Table(
    "order_lines",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("order_id", Uuid, ForeignKey(orders.c.id, ondelete="CASCADE"), nullable=False),
    Column("position", SmallInteger, nullable=False),
    Column("variant_id", Uuid, nullable=False),
    Column("product_slug", Text, nullable=False),
    Column("sku", Text, nullable=False),
    Column("title", Text, nullable=False),
    Column("scale_code", Text, nullable=False),
    Column("finish_code", Text, nullable=False),
    Column("unit_price_cents", Integer, nullable=False),
    Column("quantity", SmallInteger, nullable=False),
    Column("line_total_cents", Integer, nullable=False),
    # The photo shown with the line; the image may be gone one day, the line stays.
    Column("image_asset_id", Uuid),
    CheckConstraint("quantity BETWEEN 1 AND 99", name="quantity_range"),
    CheckConstraint("unit_price_cents >= 0", name="price_non_negative"),
    CheckConstraint("line_total_cents = unit_price_cents * quantity", name="line_total"),
    CheckConstraint("position >= 0", name="position_non_negative"),
    Index("order_lines_order_idx", "order_id", "position", unique=True),
    schema=SCHEMA,
)

payments = Table(
    "payments",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("order_id", Uuid, ForeignKey(orders.c.id, ondelete="CASCADE"), nullable=False),
    Column("provider", Text, nullable=False),
    Column("provider_ref", Text, nullable=False),
    Column("status", StrEnumType(PaymentStatus), nullable=False),
    Column("amount_cents", Integer, nullable=False),
    # Idempotency-Key of the payment request and a hash of the request.
    Column("idempotency_key", Uuid, nullable=False, unique=True),
    Column("request_fingerprint", CHAR(64), nullable=False),
    Column("failure_code", Text),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    # The provider's page while the customer pays there (ADR 0019).
    Column("checkout_url", Text),
    # The provider's transaction of a captured payment, which a refund names.
    Column("transaction_ref", Text),
    # What went back so far (ADR 0020): part after a return, all of it when refunded.
    Column("refunded_cents", Integer, nullable=False, server_default=text("0")),
    # A bank transfer's refunds go back by hand (ADR 0040): what was transferred back so
    # far, and while some is open the account it goes to (forgotten once repaid).
    Column("repaid_cents", Integer, nullable=False, server_default=text("0")),
    Column("repay_holder", Text),
    Column("repay_iban", Text),
    CheckConstraint("status IN ('pending', 'captured', 'failed', 'refunded')", name="status"),
    CheckConstraint("amount_cents >= 0", name="amount_non_negative"),
    CheckConstraint("request_fingerprint ~ '^[0-9a-f]{64}$'", name="request_fingerprint_format"),
    CheckConstraint("(status = 'failed') = (failure_code IS NOT NULL)", name="failure_code"),
    # A pending payment waits on the provider's page, or for a bank transfer (ADR 0022).
    CheckConstraint(
        "(status = 'pending' AND provider NOT IN ('bank_transfer', 'stand')) "
        "= (checkout_url IS NOT NULL)",
        name="checkout_url",
    ),
    CheckConstraint(
        "refunded_cents >= 0 AND refunded_cents <= amount_cents", name="refunded_cents_range"
    ),
    CheckConstraint(
        "status <> 'refunded' OR refunded_cents = amount_cents", name="refunded_in_full"
    ),
    CheckConstraint(
        "repaid_cents >= 0 AND repaid_cents <= refunded_cents", name="repaid_cents_range"
    ),
    CheckConstraint("(repay_holder IS NULL) = (repay_iban IS NULL)", name="repay_account_complete"),
    Index("payments_provider_ref_idx", "provider", "provider_ref", unique=True),
    Index("payments_order_idx", "order_id"),
    # One trip to the provider's page at a time; the open ones are what the worker checks.
    Index(
        "payments_one_pending_idx",
        "order_id",
        unique=True,
        postgresql_where=text("status = 'pending'"),
    ),
    schema=SCHEMA,
)

customer_addresses = Table(
    "customer_addresses",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("account_id", Uuid, nullable=False),
    Column("account_kind", Text, nullable=False, server_default=text(f"'{CUSTOMER_KIND}'")),
    Column("label", Text, nullable=False, server_default=text("''")),
    Column("recipient", Text, nullable=False),
    Column("street", Text, nullable=False),
    Column("postal_code", Text, nullable=False),
    Column("city", Text, nullable=False),
    Column("country_code", CHAR(2), nullable=False),
    Column("is_default", Boolean, nullable=False, server_default=text("false")),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    CheckConstraint(f"account_kind = '{CUSTOMER_KIND}'", name="account_kind"),
    CheckConstraint("country_code ~ '^[A-Z]{2}$'", name="country_code_format"),
    # Deleting an account removes its book first (sales reacts to identity.account.deleted).
    ForeignKeyConstraint(
        ["account_id", "account_kind"], list(CUSTOMER_REFERENCE), ondelete="RESTRICT"
    ),
    # At most one default per book, checked at commit: switching it is a single step.
    ExcludeConstraint(
        ("account_id", "="),
        name="ex_customer_addresses_one_default",
        using="btree",
        where=text("is_default"),
        deferrable=True,
        initially="DEFERRED",
    ),
    Index("customer_addresses_account_idx", "account_id"),
    schema=SCHEMA,
)


# Declarations of withdrawal (§ 356a BGB, ADR 0020), kept as they came in.
withdrawals = Table(
    "withdrawals",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("received_at", DateTime(timezone=True), nullable=False),
    Column("name", Text, nullable=False),
    Column("order_reference", Text, nullable=False),
    Column("email", Text, nullable=False),
    Column("scope", Text, nullable=False, server_default=text("''")),
    # Set when number and e-mail address fit an order; orders are never deleted.
    Column("order_id", Uuid, ForeignKey(orders.c.id, ondelete="RESTRICT")),
    CheckConstraint("name <> ''", name="name_not_empty"),
    CheckConstraint("order_reference <> ''", name="order_reference_not_empty"),
    Index("withdrawals_received_idx", "received_at"),
    Index("withdrawals_order_idx", "order_id"),
    schema=SCHEMA,
)


# Shipping labels booked with the carrier (ADR 0023). A cancelled label stays for the
# record; at most one label of an order is in force.
shipping_labels = Table(
    "shipping_labels",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("order_id", Uuid, ForeignKey(orders.c.id, ondelete="RESTRICT"), nullable=False),
    Column("carrier", Text, nullable=False),
    Column("product", StrEnumType(ShippingProduct), nullable=False),
    Column("shipment_number", Text, nullable=False),
    Column("weight_g", Integer, nullable=False),
    Column("print_format", Text, nullable=False),
    # The PDF as the carrier sent it: a few dozen kilobytes.
    Column("document", LargeBinary, nullable=False),
    Column("status", StrEnumType(LabelStatus), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("cancelled_at", DateTime(timezone=True)),
    CheckConstraint("product IN ('V01PAK', 'V53WPAK')", name="product"),
    CheckConstraint("status IN ('active', 'cancelled')", name="status"),
    CheckConstraint("shipment_number <> ''", name="shipment_number_not_empty"),
    CheckConstraint("weight_g BETWEEN 10 AND 31500", name="weight_range"),
    CheckConstraint("(status = 'cancelled') = (cancelled_at IS NOT NULL)", name="cancelled_at"),
    Index(
        "shipping_labels_one_active_idx",
        "order_id",
        unique=True,
        postgresql_where=text("status = 'active'"),
    ),
    Index("shipping_labels_order_idx", "order_id", "created_at"),
    schema=SCHEMA,
)


# Return labels for customers (ADR 0057): kept for the record, several per order possible.
return_labels = Table(
    "return_labels",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("order_id", Uuid, ForeignKey(orders.c.id, ondelete="RESTRICT"), nullable=False),
    Column("carrier", Text, nullable=False),
    Column("shipment_number", Text, nullable=False),
    Column("weight_g", Integer, nullable=False),
    Column("document", LargeBinary, nullable=False),
    Column("qr_code", LargeBinary),
    Column("created_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("shipment_number <> ''", name="shipment_number_not_empty"),
    CheckConstraint("weight_g BETWEEN 10 AND 31500", name="weight_range"),
    Index("return_labels_order_idx", "order_id", "created_at"),
    schema=SCHEMA,
)


# Labels of replacement parcels (ADR 0061): kept with the order as its note.
replacement_labels = Table(
    "replacement_labels",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("order_id", Uuid, ForeignKey(orders.c.id, ondelete="RESTRICT"), nullable=False),
    Column("reason", StrEnumType(ReplacementReason), nullable=False),
    Column("note", Text, nullable=False, server_default=text("''")),
    Column("from_stock", Boolean, nullable=False),
    Column("carrier", Text, nullable=False),
    Column("product", StrEnumType(ShippingProduct), nullable=False),
    Column("shipment_number", Text, nullable=False),
    Column("weight_g", Integer, nullable=False),
    Column("print_format", Text, nullable=False),
    Column("document", LargeBinary, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("reason IN ('transport_damage', 'lost', 'wrong_item', 'other')", name="reason"),
    CheckConstraint("product IN ('V01PAK', 'V53WPAK')", name="product"),
    CheckConstraint("shipment_number <> ''", name="shipment_number_not_empty"),
    CheckConstraint("weight_g BETWEEN 10 AND 31500", name="weight_range"),
    Index("replacement_labels_order_idx", "order_id", "created_at"),
    schema=SCHEMA,
)


# Invoices and corrections (ADR 0038): issued once, never changed, kept for ten years.
invoices = Table(
    "invoices",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("order_id", Uuid, ForeignKey(orders.c.id, ondelete="RESTRICT"), nullable=False),
    Column("kind", StrEnumType(InvoiceKind), nullable=False),
    Column("number", Text, nullable=False, unique=True),
    # "order" for the order's invoice, the refund event's id for a correction.
    Column("source", Text, nullable=False),
    Column("total_cents", Integer, nullable=False),
    Column("tax_cents", Integer, nullable=False),
    # The PDF as the customer received it: a few dozen kilobytes.
    Column("document", LargeBinary, nullable=False),
    Column("issued_at", DateTime(timezone=True), nullable=False),
    Column("corrects_id", Uuid, ForeignKey("sales.invoices.id", ondelete="RESTRICT")),
    CheckConstraint("kind IN ('invoice', 'correction')", name="kind"),
    CheckConstraint("number ~ '^(RE|RK)-[0-9]{4}-[0-9]{5,}$'", name="number_format"),
    CheckConstraint("(kind = 'invoice') = (corrects_id IS NULL)", name="correction_names_invoice"),
    CheckConstraint(
        "(kind = 'invoice' AND total_cents >= 0) OR (kind = 'correction' AND total_cents < 0)",
        name="total_sign",
    ),
    Index("invoices_order_source_idx", "order_id", "source", unique=True),
    schema=SCHEMA,
)

# The last number given out per series and year; locked while an invoice is issued, so
# the numbers run without gaps.
invoice_counters = Table(
    "invoice_counters",
    metadata,
    Column("kind", StrEnumType(InvoiceKind), nullable=False),
    Column("year", SmallInteger, nullable=False),
    Column("last_serial", Integer, nullable=False),
    PrimaryKeyConstraint("kind", "year"),
    CheckConstraint("kind IN ('invoice', 'correction')", name="kind"),
    CheckConstraint("last_serial > 0", name="last_serial_positive"),
    schema=SCHEMA,
)


# The fair's iPad (ADR 0058): only the token's hash is kept.
kiosks = Table(
    "kiosks",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("token_hash", CHAR(64), nullable=False, unique=True),
    Column("started_by", Uuid, nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("ended_at", DateTime(timezone=True)),
    CheckConstraint("expires_at > started_at", name="expires_after_start"),
    schema=SCHEMA,
)

# What a customer wished for beyond the shop (Sonderwunsch, ADR 0058): on the fair's
# iPad, on the shop's page, or on the phone.
fair_wishes = Table(
    "fair_wishes",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("kiosk_id", Uuid, ForeignKey("sales.kiosks.id", ondelete="CASCADE")),
    Column("source", Text, nullable=False, server_default=text("'fair'")),
    Column("name", Text, nullable=False),
    Column("email", Text, nullable=False),
    Column("phone", Text, nullable=False, server_default=text("''")),
    Column("text", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("done_at", DateTime(timezone=True)),
    CheckConstraint("text <> ''", name="text"),
    CheckConstraint("source IN ('fair', 'shop', 'phone')", name="source"),
    Index("fair_wishes_created_idx", "created_at"),
    schema=SCHEMA,
)


expenses = Table(
    "expenses",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("spent_on", Date, nullable=False),
    Column("category", Text, nullable=False),
    Column("description", Text, nullable=False, server_default=text("''")),
    Column("gross_cents", Integer, nullable=False),
    Column("vat_percent", SmallInteger, nullable=False),
    Column("created_by", Uuid),
    Column("created_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("gross_cents > 0", name="gross_positive"),
    CheckConstraint("vat_percent IN (0, 7, 19)", name="vat_percent"),
    CheckConstraint(
        "category IN ('material', 'shipping', 'fees', 'software', 'fair', 'equipment', 'other')",
        name="category",
    ),
    Index("expenses_spent_on_idx", "spent_on"),
    schema=SCHEMA,
)
