"""Tables of the ``site`` schema (created by migration 0006_site).

Constraint names follow ``platform.db.NAMING_CONVENTION``; the migration spells them out.
"""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    PrimaryKeyConstraint,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, CITEXT

from modellbahn.modules.media.contracts.images import IMAGE_REFERENCE
from modellbahn.modules.site.domain.model import SubscriptionStatus
from modellbahn.platform.db import StrEnumType, metadata

SCHEMA = "site"

fairs = Table(
    "fairs",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("name", Text, nullable=False),
    Column("venue", Text, nullable=False),
    Column("street", Text, nullable=False),
    Column("postal_code", Text, nullable=False),
    Column("city", Text, nullable=False),
    Column("booth", Text, nullable=False),
    Column("hours", Text, nullable=False),
    Column("website_url", Text, nullable=False),
    Column("note", Text, nullable=False),
    Column("starts_on", Date, nullable=False),
    Column("ends_on", Date, nullable=False),
    Column("published", Boolean, nullable=False),
    Column("announced_at", DateTime(timezone=True)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    # A photo of the fair (the booth, say; ADR 0044). Deleting the image drops it here.
    Column("image_asset_id", Uuid, ForeignKey(IMAGE_REFERENCE[0], ondelete="SET NULL")),
    CheckConstraint("name <> ''", name="name"),
    CheckConstraint("city <> ''", name="city"),
    CheckConstraint("ends_on >= starts_on", name="dates"),
    CheckConstraint("ends_on - starts_on < 14", name="length"),
    CheckConstraint("announced_at IS NULL OR published", name="announced_published"),
    # The shop asks for published fairs by their last day.
    Index("fairs_published_ends_on_idx", "ends_on", postgresql_where=text("published")),
    schema=SCHEMA,
)

subscriptions = Table(
    "subscriptions",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("email", CITEXT, nullable=False),
    Column("status", StrEnumType(SubscriptionStatus), nullable=False),
    Column("consent", Text, nullable=False),
    Column("unsubscribe_token", Text, nullable=False),
    Column("confirm_token_hash", Text),
    Column("confirm_expires_at", DateTime(timezone=True)),
    Column("confirm_requested_at", DateTime(timezone=True), nullable=False),
    Column("confirmed_at", DateTime(timezone=True)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("email"),
    UniqueConstraint("unsubscribe_token"),
    UniqueConstraint("confirm_token_hash"),
    CheckConstraint("status IN ('pending', 'confirmed')", name="status"),
    CheckConstraint("(status = 'confirmed') = (confirmed_at IS NOT NULL)", name="confirmed_at"),
    CheckConstraint(
        "(confirm_token_hash IS NULL) = (confirm_expires_at IS NULL)", name="confirm_token"
    ),
    schema=SCHEMA,
)

mailings = Table(
    "mailings",
    metadata,
    Column("fair_id", Uuid, ForeignKey("site.fairs.id", ondelete="CASCADE"), primary_key=True),
    Column(
        "subscription_id",
        Uuid,
        ForeignKey("site.subscriptions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("sent_at", DateTime(timezone=True), nullable=False),
    schema=SCHEMA,
)

# Visitors per day (ADR 0043, migration 0030). The salt lives as long as its day.
visit_days = Table(
    "visit_days",
    metadata,
    Column("day", Date, primary_key=True),
    Column("salt", LargeBinary),
    Column("visitors", Integer, nullable=False),
    Column("page_views", Integer, nullable=False),
    CheckConstraint("visitors >= 0 AND page_views >= visitors", name="counts"),
    schema=SCHEMA,
)

visit_marks = Table(
    "visit_marks",
    metadata,
    Column("day", Date, nullable=False),
    Column("mark", Text, nullable=False),
    PrimaryKeyConstraint("day", "mark"),
    schema=SCHEMA,
)

# The projects on /projekte (migration 0041); the domain keeps them as plain rows.
projects = Table(
    "projects",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("name", Text, nullable=False),
    Column("scales", ARRAY(Text), nullable=False),
    Column("stage", Text, nullable=False),
    Column("note", Text, nullable=False),
    Column("timing", Text, nullable=False),
    # Photos of the model, in order (migration 0044); no foreign key into an array.
    Column("photo_ids", ARRAY(Uuid), nullable=False, server_default=text("'{}'")),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("name <> ''", name="name"),
    CheckConstraint("stage IN ('idee', 'konstruktion', 'probedruck', 'bald')", name="stage"),
    schema=SCHEMA,
)

# The help topics under "Hilfestellung" (migration 0044).
help_topics = Table(
    "help_topics",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("title", Text, nullable=False),
    Column("summary", Text, nullable=False),
    Column("text", Text, nullable=False),
    Column("photo_ids", ARRAY(Uuid), nullable=False),
    # Where the photos stand beside the text (migration 0046).
    Column("photo_layout", Text, nullable=False, server_default="below"),
    Column("published", Boolean, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("title <> ''", name="title"),
    CheckConstraint("photo_layout IN ('below', 'beside')", name="photo_layout"),
    schema=SCHEMA,
)
