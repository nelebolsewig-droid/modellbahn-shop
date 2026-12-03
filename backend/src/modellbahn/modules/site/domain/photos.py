"""Photos kept with shop content (projects, help topics): uploaded images, in order."""

from collections.abc import Iterable
from typing import Final
from uuid import UUID

from modellbahn.modules.site.domain.errors import InvalidFieldError

PHOTOS_MAX: Final = 12


def checked_photo_ids(values: Iterable[UUID]) -> list[UUID]:
    """The photos in the order given, each once; at most ``PHOTOS_MAX``."""
    ids = list(dict.fromkeys(values))
    if len(ids) > PHOTOS_MAX:
        raise InvalidFieldError("photo_ids", "too_many", f"at most {PHOTOS_MAX} photos")
    return ids
