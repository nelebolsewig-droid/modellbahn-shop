"""The shop's projects: models the workshop is working on, from idea to "soon in the shop".

The staff keep them in the Stellwerk; the shop shows all of them on /projekte, the most
advanced first. A project is no product: once a model is in the shop, it is deleted here.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Final
from uuid import UUID

from modellbahn.modules.site.domain.errors import InvalidFieldError
from modellbahn.modules.site.domain.photos import checked_photo_ids
from modellbahn.platform.ids import new_id

PROJECT_NAME_MAX_LENGTH: Final = 120
PROJECT_NOTE_MAX_LENGTH: Final = 400
PROJECT_TIMING_MAX_LENGTH: Final = 60
SCALE_MAX_LENGTH: Final = 10
SCALES_MAX: Final = 8


class ProjectStage(StrEnum):
    """The four stations of a model, in order."""

    IDEA = "idee"
    DESIGN = "konstruktion"
    TEST_PRINT = "probedruck"
    SOON = "bald"

    @property
    def rank(self) -> int:
        return list(ProjectStage).index(self)


def _text(field: str, value: str, max_length: int, *, required: bool) -> str:
    value = value.strip()
    if required and not value:
        raise InvalidFieldError(field, "required", "must not be empty")
    if len(value) > max_length:
        raise InvalidFieldError(field, "too_long", f"at most {max_length} characters")
    return value


def _scales(values: list[str]) -> list[str]:
    scales: list[str] = []
    for value in values:
        scale = _text("scales", value, SCALE_MAX_LENGTH, required=False)
        if scale and scale not in scales:
            scales.append(scale)
    if len(scales) > SCALES_MAX:
        raise InvalidFieldError("scales", "too_many", f"at most {SCALES_MAX} scales")
    return scales


@dataclass(frozen=True, slots=True)
class ProjectDetails:
    """What the staff enter, checked and trimmed."""

    name: str
    scales: list[str]
    stage: ProjectStage
    note: str = ""
    timing: str = ""
    photo_ids: list[UUID] = field(default_factory=list)
    """Photos of the model (uploaded images), the first leads on /projekte."""

    def __post_init__(self) -> None:
        object.__setattr__(self, "photo_ids", checked_photo_ids(self.photo_ids))
        object.__setattr__(
            self, "name", _text("name", self.name, PROJECT_NAME_MAX_LENGTH, required=True)
        )
        object.__setattr__(self, "scales", _scales(list(self.scales)))
        object.__setattr__(
            self, "note", _text("note", self.note, PROJECT_NOTE_MAX_LENGTH, required=False)
        )
        object.__setattr__(
            self, "timing", _text("timing", self.timing, PROJECT_TIMING_MAX_LENGTH, required=False)
        )


@dataclass(frozen=True, slots=True)
class Project:
    id: UUID
    name: str
    scales: list[str]
    stage: ProjectStage
    note: str
    timing: str
    created_at: datetime
    updated_at: datetime
    photo_ids: list[UUID] = field(default_factory=list)

    @classmethod
    def create(cls, details: ProjectDetails, *, now: datetime) -> "Project":
        return cls(
            id=new_id(),
            name=details.name,
            scales=details.scales,
            stage=details.stage,
            note=details.note,
            timing=details.timing,
            photo_ids=details.photo_ids,
            created_at=now,
            updated_at=now,
        )

    def changed(self, details: ProjectDetails, *, now: datetime) -> "Project":
        return Project(
            id=self.id,
            name=details.name,
            scales=details.scales,
            stage=details.stage,
            note=details.note,
            timing=details.timing,
            photo_ids=details.photo_ids,
            created_at=self.created_at,
            updated_at=now,
        )
