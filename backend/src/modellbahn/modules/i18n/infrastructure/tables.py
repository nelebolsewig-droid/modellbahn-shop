"""Tables of the i18n module (schema ``i18n``, migration 0047)."""

from sqlalchemy import CheckConstraint, Column, DateTime, Table, Text

from modellbahn.platform.db import metadata

SCHEMA = "i18n"

translations = Table(
    "translations",
    metadata,
    Column("language", Text, primary_key=True),
    # SHA-256 of the German text (hex): the text itself may be long.
    Column("source_key", Text, primary_key=True),
    Column("source", Text, nullable=False),
    Column("text", Text, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("language IN ('en', 'fr', 'nl', 'cs', 'uk', 'ru')", name="language"),
    CheckConstraint("text <> ''", name="text"),
    schema=SCHEMA,
)
