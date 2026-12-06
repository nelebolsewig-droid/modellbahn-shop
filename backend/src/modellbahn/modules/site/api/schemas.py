"""Request and response bodies of the site API."""

from collections.abc import Mapping
from datetime import date, datetime
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from modellbahn.modules.media.contracts.images import ImageView, RenditionFormat
from modellbahn.modules.site.domain.dates import date_range
from modellbahn.modules.site.domain.help import (
    HELP_SUMMARY_MAX_LENGTH,
    HELP_TEXT_MAX_LENGTH,
    HELP_TITLE_MAX_LENGTH,
    HelpTopic,
    HelpTopicDetails,
    PhotoLayout,
)
from modellbahn.modules.site.domain.model import (
    BOOTH_MAX_LENGTH,
    CITY_MAX_LENGTH,
    EMAIL_MAX_LENGTH,
    FAIR_NAME_MAX_LENGTH,
    HOURS_MAX_LENGTH,
    NOTE_MAX_LENGTH,
    POSTAL_CODE_MAX_LENGTH,
    STREET_MAX_LENGTH,
    URL_MAX_LENGTH,
    VENUE_MAX_LENGTH,
    Fair,
    FairDetails,
)
from modellbahn.modules.site.domain.photos import PHOTOS_MAX
from modellbahn.modules.site.domain.projects import (
    PROJECT_NAME_MAX_LENGTH,
    PROJECT_NOTE_MAX_LENGTH,
    PROJECT_TIMING_MAX_LENGTH,
    SCALE_MAX_LENGTH,
    SCALES_MAX,
    Project,
    ProjectDetails,
    ProjectStage,
)
from modellbahn.platform.imprint import Imprint


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Fairs ----------------------------------------------------------------------------


class FairImageRenditionOut(BaseModel):
    name: str = Field(examples=["md"])
    format: RenditionFormat
    width: int
    height: int
    url: str


class FairImageOut(BaseModel):
    """The photo of a fair. ``ready`` once its sizes exist; the shop only gets ready ones."""

    asset_id: UUID
    ready: bool
    failed: bool
    width: int | None
    height: int | None
    dominant_color: str | None
    lqip: str | None
    renditions: list[FairImageRenditionOut]

    @classmethod
    def from_view(cls, view: ImageView) -> Self:
        return cls(
            asset_id=view.asset_id,
            ready=view.is_ready,
            failed=view.failure_code is not None and not view.is_ready,
            width=view.width,
            height=view.height,
            dominant_color=view.dominant_color,
            lqip=view.lqip,
            renditions=[
                FairImageRenditionOut.model_validate(r, from_attributes=True)
                for r in view.renditions
            ],
        )


def _image(
    fair: Fair, images: Mapping[UUID, ImageView], *, ready_only: bool
) -> FairImageOut | None:
    view = images.get(fair.image_asset_id) if fair.image_asset_id is not None else None
    if view is None or (ready_only and not view.is_ready):
        return None
    return FairImageOut.from_view(view)


def photos_of(
    ids: list[UUID], images: Mapping[UUID, ImageView], *, ready_only: bool
) -> list[FairImageOut]:
    """The photos in their order; the shop gets the ready ones only."""
    views = [images[i] for i in ids if i in images]
    return [FairImageOut.from_view(v) for v in views if v.is_ready or not ready_only]


class FairOut(BaseModel):
    """A fair as the shop shows it."""

    id: UUID
    name: str = Field(examples=["Kleinserienmesse Dresden"])
    venue: str = Field(examples=["JohannStadthalle"])
    street: str = Field(examples=["Holbeinstraße 68"])
    postal_code: str = Field(examples=["01307"])
    city: str = Field(examples=["Dresden"])
    booth: str = Field(examples=["Halle 3, Stand L04"])
    hours: str = Field(description="Opening hours, one line per day.")
    website_url: str
    note: str
    starts_on: date
    ends_on: date
    when: str = Field(description="The dates in German.", examples=["7. November 2026"])
    image: FairImageOut | None = Field(default=None, description="A photo of the fair, if any.")

    @classmethod
    def from_fair(cls, fair: Fair, images: Mapping[UUID, ImageView] | None = None) -> Self:
        return cls(
            id=fair.id,
            name=fair.name,
            venue=fair.venue,
            street=fair.street,
            postal_code=fair.postal_code,
            city=fair.city,
            booth=fair.booth,
            hours=fair.hours,
            website_url=fair.website_url,
            note=fair.note,
            starts_on=fair.starts_on,
            ends_on=fair.ends_on,
            when=date_range(fair.starts_on, fair.ends_on),
            image=_image(fair, images or {}, ready_only=True),
        )


class FairCalendarOut(BaseModel):
    upcoming: list[FairOut] = Field(description="Still to come or under way, the earliest first.")
    past: list[FairOut] = Field(description="The last few, the latest first.")


class AdminFairOut(FairOut):
    published: bool
    announced_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_fair(cls, fair: Fair, images: Mapping[UUID, ImageView] | None = None) -> Self:
        return cls(
            **FairOut.from_fair(fair).model_dump(exclude={"image"}),
            # Staff see the photo while it is still being processed, too.
            image=_image(fair, images or {}, ready_only=False),
            published=fair.published,
            announced_at=fair.announced_at,
            created_at=fair.created_at,
            updated_at=fair.updated_at,
        )


class AdminFairListOut(BaseModel):
    items: list[AdminFairOut]


class FairIn(_Request):
    """Everything about a fair; editing sends all of it again."""

    name: str = Field(min_length=1, max_length=FAIR_NAME_MAX_LENGTH)
    venue: str = Field(default="", max_length=VENUE_MAX_LENGTH)
    street: str = Field(default="", max_length=STREET_MAX_LENGTH)
    postal_code: str = Field(default="", max_length=POSTAL_CODE_MAX_LENGTH)
    city: str = Field(min_length=1, max_length=CITY_MAX_LENGTH)
    booth: str = Field(default="", max_length=BOOTH_MAX_LENGTH)
    hours: str = Field(default="", max_length=HOURS_MAX_LENGTH)
    website_url: str = Field(default="", max_length=URL_MAX_LENGTH)
    note: str = Field(default="", max_length=NOTE_MAX_LENGTH)
    starts_on: date
    ends_on: date
    published: bool = False

    def details(self) -> FairDetails:
        return FairDetails(
            name=self.name,
            venue=self.venue,
            street=self.street,
            postal_code=self.postal_code,
            city=self.city,
            booth=self.booth,
            hours=self.hours,
            website_url=self.website_url,
            note=self.note,
            starts_on=self.starts_on,
            ends_on=self.ends_on,
        )


class FairImageIn(_Request):
    """The photo to show with the fair; ``null`` takes it away."""

    asset_id: UUID | None


class AnnouncementOut(BaseModel):
    fair: AdminFairOut
    recipients: int = Field(description="Confirmed subscribers the worker is mailing now.")


# --- Fair news ------------------------------------------------------------------------


class SubscriptionIn(_Request):
    email: str = Field(min_length=3, max_length=EMAIL_MAX_LENGTH)
    consent: bool = Field(description="The visitor ticked the consent; must be true.")


class TokenIn(_Request):
    token: str = Field(min_length=1, max_length=200)


class SubscriptionCountsOut(BaseModel):
    confirmed: int
    pending: int = Field(description="Asked, not confirmed yet; deleted after a week.")


# --- Visitors -------------------------------------------------------------------------


class VisitDayOut(BaseModel):
    day: date
    visitors: int = Field(description="Different visitors that day (address and browser).")
    page_views: int


class VisitsOut(BaseModel):
    """The last days up to today, the oldest first; days without visits count 0."""

    days: list[VisitDayOut]


# --- Imprint --------------------------------------------------------------------------


class ImprintOut(BaseModel):
    """The provider details (§ 5 DDG); empty strings where nothing is configured yet."""

    shop_name: str
    company: str
    owner: str
    street: str
    postal_code: str
    city: str
    country: str
    phone: str
    email: str
    vat_id: str
    complete: bool = Field(description="Everything § 5 DDG asks for is there.")
    site_url: str = Field(
        description=(
            "The shop's public address (MB_PUBLIC_BASE_URL); the legal texts name it, e.g. "
            "where the withdrawal function is."
        ),
        examples=["https://neu.adp-modelle.de"],
    )

    @classmethod
    def from_imprint(cls, imprint: Imprint, *, site_url: str) -> Self:
        return cls(
            shop_name=imprint.shop_name,
            company=imprint.company,
            owner=imprint.owner,
            street=imprint.street,
            postal_code=imprint.postal_code,
            city=imprint.city,
            country=imprint.country,
            phone=imprint.phone,
            email=imprint.email,
            vat_id=imprint.vat_id,
            complete=imprint.is_complete,
            site_url=site_url,
        )


# --- Projects -------------------------------------------------------------------------


class ProjectIn(_Request):
    name: str = Field(max_length=PROJECT_NAME_MAX_LENGTH)
    scales: list[str] = Field(
        default_factory=list,
        max_length=SCALES_MAX,
        description=f"Planned scales, e.g. H0, TT (each at most {SCALE_MAX_LENGTH} characters).",
    )
    stage: ProjectStage
    note: str = Field(default="", max_length=PROJECT_NOTE_MAX_LENGTH)
    timing: str = Field(
        default="", max_length=PROJECT_TIMING_MAX_LENGTH, description="E.g. Frühjahr 2027."
    )
    photo_ids: list[UUID] = Field(
        default_factory=list,
        max_length=PHOTOS_MAX,
        description="Uploaded images (``studio: false``), in order; the first leads.",
    )

    def details(self) -> ProjectDetails:
        return ProjectDetails(
            name=self.name,
            scales=self.scales,
            stage=self.stage,
            note=self.note,
            timing=self.timing,
            photo_ids=self.photo_ids,
        )


class ProjectOut(BaseModel):
    id: UUID
    name: str
    scales: list[str]
    stage: ProjectStage
    note: str
    timing: str
    photos: list[FairImageOut] = Field(description="In order; the shop gets the ready ones only.")

    @classmethod
    def from_project(
        cls,
        project: Project,
        images: Mapping[UUID, ImageView] | None = None,
        *,
        ready_only: bool = True,
    ) -> Self:
        return cls(
            id=project.id,
            name=project.name,
            scales=project.scales,
            stage=project.stage,
            note=project.note,
            timing=project.timing,
            photos=photos_of(project.photo_ids, images or {}, ready_only=ready_only),
        )


class ProjectListOut(BaseModel):
    """The projects, the most advanced first."""

    items: list[ProjectOut]


# --- Help topics ----------------------------------------------------------------------


class HelpTopicIn(_Request):
    title: str = Field(max_length=HELP_TITLE_MAX_LENGTH)
    summary: str = Field(default="", max_length=HELP_SUMMARY_MAX_LENGTH)
    text: str = Field(
        default="",
        max_length=HELP_TEXT_MAX_LENGTH,
        description="The help itself; a blank line starts a new paragraph.",
    )
    photo_ids: list[UUID] = Field(
        default_factory=list,
        max_length=PHOTOS_MAX,
        description="Uploaded images (``studio: false``), in order; the first is the tile's.",
    )
    photo_layout: PhotoLayout = Field(
        default=PhotoLayout.BELOW,
        description="Where the photos stand on a wide screen: below the text or beside it.",
    )
    published: bool = False

    def details(self) -> HelpTopicDetails:
        return HelpTopicDetails(
            title=self.title,
            summary=self.summary,
            text=self.text,
            photo_ids=self.photo_ids,
            photo_layout=self.photo_layout,
            published=self.published,
        )


class HelpTopicOut(BaseModel):
    id: UUID
    title: str
    summary: str
    text: str
    photos: list[FairImageOut]
    photo_layout: PhotoLayout
    published: bool
    updated_at: datetime

    @classmethod
    def from_topic(
        cls, topic: HelpTopic, images: Mapping[UUID, ImageView], *, ready_only: bool = True
    ) -> Self:
        return cls(
            id=topic.id,
            title=topic.title,
            summary=topic.summary,
            text=topic.text,
            photos=photos_of(topic.photo_ids, images, ready_only=ready_only),
            photo_layout=topic.photo_layout,
            published=topic.published,
            updated_at=topic.updated_at,
        )


class HelpTopicListOut(BaseModel):
    """The help topics, the oldest first."""

    items: list[HelpTopicOut]
