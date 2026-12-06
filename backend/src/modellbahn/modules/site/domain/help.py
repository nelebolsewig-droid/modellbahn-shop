"""The help topics under "Hilfestellung": how to build, glue and paint the kits.

The staff write them in the Stellwerk, each with photos and a text; the shop shows the
published ones as tiles, the oldest first, so a series of steps keeps its order.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Final
from uuid import UUID

from modellbahn.modules.site.domain.errors import InvalidFieldError
from modellbahn.modules.site.domain.photos import checked_photo_ids
from modellbahn.platform.ids import new_id

HELP_TITLE_MAX_LENGTH: Final = 120
HELP_SUMMARY_MAX_LENGTH: Final = 240
HELP_TEXT_MAX_LENGTH: Final = 8000


class PhotoLayout(StrEnum):
    """Where a help topic's photos stand on a wide screen (phones always show them below)."""

    BELOW = "below"
    """Under the text, which takes the full width."""
    BESIDE = "beside"
    """To the right of the text."""


def _text(field_name: str, value: str, max_length: int, *, required: bool) -> str:
    value = value.strip()
    if required and not value:
        raise InvalidFieldError(field_name, "required", "must not be empty")
    if len(value) > max_length:
        raise InvalidFieldError(field_name, "too_long", f"at most {max_length} characters")
    return value


@dataclass(frozen=True, slots=True)
class HelpTopicDetails:
    """What the staff enter, checked and trimmed."""

    title: str
    summary: str = ""
    """One line on the tile."""
    text: str = ""
    """The help itself; a blank line starts a new paragraph."""
    photo_ids: list[UUID] = field(default_factory=list)
    photo_layout: PhotoLayout = PhotoLayout.BELOW
    published: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "title", _text("title", self.title, HELP_TITLE_MAX_LENGTH, required=True)
        )
        object.__setattr__(
            self,
            "summary",
            _text("summary", self.summary, HELP_SUMMARY_MAX_LENGTH, required=False),
        )
        object.__setattr__(
            self, "text", _text("text", self.text, HELP_TEXT_MAX_LENGTH, required=False)
        )
        object.__setattr__(self, "photo_ids", checked_photo_ids(self.photo_ids))


@dataclass(frozen=True, slots=True)
class HelpTopic:
    id: UUID
    title: str
    summary: str
    text: str
    photo_ids: list[UUID]
    photo_layout: PhotoLayout
    published: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def create(cls, details: HelpTopicDetails, *, now: datetime) -> "HelpTopic":
        return cls(
            id=new_id(),
            title=details.title,
            summary=details.summary,
            text=details.text,
            photo_ids=details.photo_ids,
            photo_layout=details.photo_layout,
            published=details.published,
            created_at=now,
            updated_at=now,
        )

    def changed(self, details: HelpTopicDetails, *, now: datetime) -> "HelpTopic":
        return HelpTopic(
            id=self.id,
            title=details.title,
            summary=details.summary,
            text=details.text,
            photo_ids=details.photo_ids,
            photo_layout=details.photo_layout,
            published=details.published,
            created_at=self.created_at,
            updated_at=now,
        )
