"""Languages and the key a German text is found by."""

import hashlib
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

SOURCE_MAX_LENGTH: Final = 20_000
"""Longer than the longest text the shop keeps (a product description, 8000 for help)."""


class Language(StrEnum):
    """The languages the shop is translated into; German is the original."""

    EN = "en"
    FR = "fr"
    NL = "nl"
    CS = "cs"
    UK = "uk"
    RU = "ru"


def source_key(source: str) -> str:
    """The key a German text is stored and found by (its SHA-256, hex)."""
    return hashlib.sha256(source.encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class Translation:
    language: Language
    source: str
    text: str
