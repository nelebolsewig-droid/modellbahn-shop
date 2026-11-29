"""The catalogue model: products, the scales they come in, their variants and gallery.

A *product* ("IFA ADK 70 Autokran") comes *in scales* (H0, TT), and each scale is sold
as *variants*: as a kit (*Bausatz*) and as a finished model (*Fertigmodell*), the
latter in one variant per colour. The product is the aggregate
root: every change goes through it and raises its version, so two people editing the
same product cannot overwrite each other unnoticed.

Plain dataclasses without any framework, mapped imperatively by the infrastructure.
Every method that depends on time takes ``now``.
"""

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import Enum, StrEnum, auto
from typing import Final, Literal
from uuid import UUID

from modellbahn.modules.catalog.domain.errors import (
    InvalidFieldError,
    InvalidProductStateError,
    ProductNotDeletableError,
    ProductNotPublishableError,
    ProductScaleNotFoundError,
    PublishBlocker,
    ScaleAlreadyAddedError,
    SlugLockedError,
    UnknownReferenceError,
    VariantAlreadyExistsError,
    VariantNotFoundError,
)
from modellbahn.modules.catalog.domain.events import (
    ProductArchived,
    ProductPublished,
    ProductUpdated,
)
from modellbahn.modules.catalog.domain.text import check_slug, multi_line, single_line
from modellbahn.platform.ids import new_id

PRODUCT_NAME_MAX_LENGTH: Final = 120
SUMMARY_MAX_LENGTH: Final = 280
DESCRIPTION_MAX_LENGTH: Final = 10_000
PROTOTYPE_MAX_LENGTH: Final = 200
CATEGORY_NAME_MAX_LENGTH: Final = 60
ALT_TEXT_MAX_LENGTH: Final = 250
COLOR_MAX_LENGTH: Final = 40
GALLERY_MAX_SIZE: Final = 40
# 100 000 €: far above anything this shop sells, low enough to catch a typo.
PRICE_MAX_CENTS: Final = 10_000_000
DIMENSION_MAX_MM: Final = Decimal(10_000)
WEIGHT_MAX_G: Final = 100_000
# A scale's code names it in SKUs and addresses: H0, TT, N, Z, 0, G, 124 (for 1:24).
SCALE_CODE: Final = re.compile(r"[A-Z0-9]{1,4}")
SCALE_NAME_MAX_LENGTH: Final = 20
SCALE_RATIO_MIN: Final = Decimal(1)
SCALE_RATIO_MAX: Final = Decimal(1000)
TRACK_GAUGE_MAX_MM: Final = Decimal("999.9")
# Made to order: how long the workshop needs, as a range of weeks the shop shows. Every
# variant is made again when the shelves run short, within the shop's lead time unless
# it has its own (ADR 0029); the shop starts with two to four weeks.
LEAD_TIME_MAX_WEEKS: Final = 52
DEFAULT_LEAD_TIME_WEEKS: Final = (2, 4)
# GS1 reserves the prefixes 20 to 29 for numbers used inside one company.
INTERNAL_GTIN_PREFIX: Final = "20"
_GTIN_SERIAL_DIGITS: Final = 10


class _Unset(Enum):
    UNSET = auto()


UNSET: Final = _Unset.UNSET
"""Marks a field a partial update leaves as it is (``None`` clears a field)."""

type Maybe[T] = T | Literal[_Unset.UNSET]


class ProductStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class ProductLabel(StrEnum):
    """The line a product is sold under: the workshop's own or a partner label."""

    ADP = "adp"
    VEHICLE_WORLD = "vehicle-world"
    MILMOD = "milmod"


class MediaRole(StrEnum):
    """What a gallery image shows."""

    GALLERY = "gallery"
    DETAIL = "detail"
    SCALE_COMPARISON = "scale_comparison"


# --- Reference data -------------------------------------------------------------------


@dataclass(eq=False, kw_only=True)
class Scale:
    """A scale such as H0: models at 1:87. Railway models of it run on 16.5 mm track;
    road vehicles have a scale but no track, so the gauge is optional.

    The code is fixed once created: it is part of every SKU and of the shop's addresses.
    """

    code: str
    name: str
    ratio_denominator: Decimal
    track_gauge_mm: Decimal | None

    @classmethod
    def create(
        cls, *, code: str, name: str, ratio_denominator: Decimal, track_gauge_mm: Decimal | None
    ) -> "Scale":
        return cls(
            code=_scale_code(code),
            name=single_line(name, field="name", max_length=SCALE_NAME_MAX_LENGTH),
            ratio_denominator=_ratio(ratio_denominator),
            track_gauge_mm=_track_gauge(track_gauge_mm),
        )

    def change(
        self,
        *,
        name: Maybe[str] = UNSET,
        ratio_denominator: Maybe[Decimal] = UNSET,
        track_gauge_mm: Maybe[Decimal | None] = UNSET,
    ) -> None:
        if name is not UNSET:
            self.name = single_line(name, field="name", max_length=SCALE_NAME_MAX_LENGTH)
        if ratio_denominator is not UNSET:
            self.ratio_denominator = _ratio(ratio_denominator)
        if track_gauge_mm is not UNSET:
            self.track_gauge_mm = _track_gauge(track_gauge_mm)

    @property
    def ratio(self) -> str:
        """``1:87``, ``1:22,5`` - written the German way."""
        number = self.ratio_denominator.normalize()
        text = f"{number:f}".replace(".", ",")
        return f"1:{text}"


def _scale_code(value: str) -> str:
    code = value.strip().upper()
    if not SCALE_CODE.fullmatch(code):
        raise InvalidFieldError("code", "invalid", "one to four letters or digits, e.g. H0")
    return code


def _one_decimal(value: Decimal, *, field: str) -> Decimal:
    if not value.is_finite() or value != value.quantize(Decimal("0.1")):
        raise InvalidFieldError(field, "invalid", "a number with at most one decimal place")
    return value.quantize(Decimal("0.1"))


def _ratio(value: Decimal) -> Decimal:
    ratio = _one_decimal(value, field="ratio_denominator")
    if not SCALE_RATIO_MIN < ratio <= SCALE_RATIO_MAX:
        raise InvalidFieldError("ratio_denominator", "out_of_range", "between 1:1 and 1:1000")
    return ratio


def _track_gauge(value: Decimal | None) -> Decimal | None:
    if value is None:
        return None
    gauge = _one_decimal(value, field="track_gauge_mm")
    if not Decimal(0) < gauge <= TRACK_GAUGE_MAX_MM:
        raise InvalidFieldError("track_gauge_mm", "out_of_range", "above 0 and plausible")
    return gauge


@dataclass(frozen=True, slots=True)
class Finish:
    """How a variant is delivered; its letter ends the SKU.

    A finished model comes in colours (``colored``), a kit does not. A finish that is
    no longer ``offered`` (primed, since October 2026) takes no new variants; the old
    ones stay for the stock and the orders that name them.
    """

    code: str
    name: str
    sku_letter: str
    position: int
    colored: bool = False
    offered: bool = True


@dataclass(frozen=True, slots=True)
class Epoch:
    """A period of German railway history, e.g. Epoche III (1949-1970)."""

    code: str
    name: str
    period: str
    position: int


# --- Numbers --------------------------------------------------------------------------


def ean13_check_digit(first_twelve: str) -> int:
    """GS1 check digit: weights 1 and 3 alternating from the left, then to the next ten."""
    if len(first_twelve) != 12 or not first_twelve.isdigit():  # noqa: PLR2004
        msg = "twelve digits expected"
        raise ValueError(msg)
    total = sum(int(digit) * (3 if index % 2 else 1) for index, digit in enumerate(first_twelve))
    return (10 - total % 10) % 10


def internal_gtin(serial: int) -> str:
    """The EAN-13 for the ``serial``-th variant: prefix 20, ten digits, check digit."""
    if not 0 < serial < 10**_GTIN_SERIAL_DIGITS:
        msg = f"serial {serial} does not fit {_GTIN_SERIAL_DIGITS} digits"
        raise ValueError(msg)
    body = f"{INTERNAL_GTIN_PREFIX}{serial:0{_GTIN_SERIAL_DIGITS}d}"
    return f"{body}{ean13_check_digit(body)}"


def variant_sku(product_number: int, scale_code: str, finish: Finish, sequence: int = 1) -> str:
    """Readable article number, e.g. ``MB-000042-H0-F`` for a finished H0 model.

    Further colours of the same finish count on: ``MB-000042-H0-F2``, ``-F3``.
    """
    suffix = "" if sequence == 1 else str(sequence)
    return f"MB-{product_number:06d}-{scale_code.upper()}-{finish.sku_letter}{suffix}"


def normalize_color(value: str) -> str:
    """A colour as the shop shows it: one line, first letter capital ("hellblau" → "Hellblau")."""
    cleaned = single_line(value, field="color", max_length=COLOR_MAX_LENGTH, required=False)
    return cleaned[:1].upper() + cleaned[1:]


def check_lead_time(lead_time_weeks: tuple[int, int]) -> tuple[int, int]:
    """A range of weeks from 1 to 52, the upper bound not below the lower one."""
    shortest, longest = lead_time_weeks
    if not 1 <= shortest <= LEAD_TIME_MAX_WEEKS:
        raise InvalidFieldError(
            "lead_time_min_weeks", "out_of_range", f"1 to {LEAD_TIME_MAX_WEEKS} weeks"
        )
    if not shortest <= longest <= LEAD_TIME_MAX_WEEKS:
        raise InvalidFieldError(
            "lead_time_max_weeks", "out_of_range", f"the minimum to {LEAD_TIME_MAX_WEEKS} weeks"
        )
    return shortest, longest


def check_price(price_cents: int, compare_at_price_cents: int | None) -> None:
    if not 0 <= price_cents <= PRICE_MAX_CENTS:
        raise InvalidFieldError("price_cents", "out_of_range", "price out of range")
    if compare_at_price_cents is not None and not (
        price_cents < compare_at_price_cents <= PRICE_MAX_CENTS
    ):
        raise InvalidFieldError(
            "compare_at_price_cents", "not_above_price", "must be above the price"
        )


@dataclass(frozen=True, slots=True)
class Dimensions:
    """Size and weight of the model in one scale; any of them may be unknown."""

    length_mm: Decimal | None = None
    width_mm: Decimal | None = None
    height_mm: Decimal | None = None
    weight_g: int | None = None

    def __post_init__(self) -> None:
        for name in ("length_mm", "width_mm", "height_mm"):
            value: Decimal | None = getattr(self, name)
            if value is not None and not Decimal(0) < value <= DIMENSION_MAX_MM:
                raise InvalidFieldError(name, "out_of_range", "must be above 0 and plausible")
        if self.weight_g is not None and not 0 < self.weight_g <= WEIGHT_MAX_G:
            raise InvalidFieldError("weight_g", "out_of_range", "must be above 0 and plausible")


# --- Categories -----------------------------------------------------------------------


@dataclass(eq=False, kw_only=True)
class Category:
    """A shelf of the shop, e.g. Gebäude > Stellwerke. Cycles are refused by the service."""

    id: UUID
    parent_id: UUID | None
    slug: str
    name: str
    position: int
    created_at: datetime
    updated_at: datetime

    @classmethod
    def create(
        cls, *, name: str, slug: str, parent_id: UUID | None, position: int, now: datetime
    ) -> "Category":
        return cls(
            id=new_id(),
            parent_id=parent_id,
            slug=check_slug(slug),
            name=single_line(name, field="name", max_length=CATEGORY_NAME_MAX_LENGTH),
            position=position,
            created_at=now,
            updated_at=now,
        )

    def change(
        self,
        *,
        name: Maybe[str] = UNSET,
        slug: Maybe[str] = UNSET,
        parent_id: Maybe[UUID | None] = UNSET,
        position: Maybe[int] = UNSET,
        now: datetime,
    ) -> None:
        if name is not UNSET:
            self.name = single_line(name, field="name", max_length=CATEGORY_NAME_MAX_LENGTH)
        if slug is not UNSET:
            self.slug = check_slug(slug)
        if parent_id is not UNSET:
            self.parent_id = parent_id
        if position is not UNSET:
            self.position = position
        self.updated_at = now


@dataclass(eq=False, kw_only=True)
class ProductionSettings:
    """What the whole shop promises for pieces made again: one lead time (ADR 0029).

    Every variant made again without its own lead time follows it, so changing it here
    changes them all at once.
    """

    default_lead_time_min_weeks: int
    default_lead_time_max_weeks: int
    updated_at: datetime

    @property
    def default_lead_time_weeks(self) -> tuple[int, int]:
        return self.default_lead_time_min_weeks, self.default_lead_time_max_weeks

    def change_default_lead_time(self, lead_time_weeks: tuple[int, int], now: datetime) -> None:
        try:
            shortest, longest = check_lead_time(lead_time_weeks)
        except InvalidFieldError as error:
            raise InvalidFieldError(f"default_{error.field}", error.code, error.message) from error
        self.default_lead_time_min_weeks, self.default_lead_time_max_weeks = shortest, longest
        self.updated_at = now


DECAL_FINISH: Final = "decal"
"""The finish of a decal sheet (migration 0037); a new one is a pre-order (ADR 0041)."""


def preorder_lead_time(
    lead_time_weeks: tuple[int, int] | None, available_from: date | None, today: date
) -> tuple[int, int] | None:
    """The lead time a sale counts with: for a pre-order with a date still ahead, the
    weeks until then (at least 1, at most 52), so cart, order and mails say the right
    time; otherwise the lead time as it is (ADR 0041)."""
    if lead_time_weeks is None or available_from is None or available_from <= today:
        return lead_time_weeks
    weeks = min(52, max(1, -(-(available_from - today).days // 7)))
    return weeks, weeks


# --- The product aggregate ------------------------------------------------------------


@dataclass(eq=False, kw_only=True)
class Variant:
    """What a customer buys: one scale in one finish (and colour), with SKU, EAN and price.

    A variant is sold from the shelves; when they run short the workshop makes more
    (``allow_backorder``, the default since ADR 0029), within the shop's lead time or the
    variant's own (``lead_time_*``, a range of weeks). A one-off or a model no longer
    made has ``allow_backorder`` off: sold out when the shelves are empty. ``color`` is
    empty for a kit and may be empty for a finished model that comes in one colour only.
    """

    id: UUID
    product_scale_id: UUID
    finish_code: str
    color: str = ""
    sku: str
    gtin: str
    price_cents: int
    compare_at_price_cents: int | None
    allow_backorder: bool
    active: bool
    created_at: datetime
    updated_at: datetime
    lead_time_min_weeks: int | None = None
    lead_time_max_weeks: int | None = None
    preorder: bool = False
    """Sold as a pre-order (ADR 0041): not made yet and takes long (a decal still to be
    printed, a model with a long assembly). Beyond the stock the shop says "Vorbestellen"
    instead of "Auf Wunsch gefertigt". Only for a variant made again."""
    available_from: date | None = None
    """When a pre-order is expected to ship ("voraussichtlich ab"); ``None`` shows the
    lead time in weeks. Only for a pre-order."""

    @property
    def lead_time_weeks(self) -> tuple[int, int] | None:
        """Its own lead time; ``None`` follows the shop's (or it is not made again)."""
        if self.lead_time_min_weeks is None or self.lead_time_max_weeks is None:
            return None
        return self.lead_time_min_weeks, self.lead_time_max_weeks

    def set_lead_time(self, lead_time_weeks: tuple[int, int] | None) -> None:
        """Its own lead time, or ``None`` for the shop's. One not made again has none."""
        if lead_time_weeks is None or not self.allow_backorder:
            self.lead_time_min_weeks = self.lead_time_max_weeks = None
        else:
            self.lead_time_min_weeks, self.lead_time_max_weeks = check_lead_time(lead_time_weeks)

    def set_preorder(self, preorder: bool, available_from: date | None) -> None:
        """Pre-order or not, with its expected date. One not made again is no pre-order;
        only a pre-order has a date."""
        self.preorder = preorder and self.allow_backorder
        self.available_from = available_from if self.preorder else None

    def made_within(self, shop_lead_time: tuple[int, int]) -> tuple[int, int] | None:
        """How many weeks making more takes: its own lead time or the shop's; ``None``
        when it is not made again."""
        if not self.allow_backorder:
            return None
        return self.lead_time_weeks or shop_lead_time


@dataclass(eq=False, kw_only=True)
class ProductScale:
    """The product in one scale, with the model's size in that scale."""

    id: UUID
    product_id: UUID
    scale_code: str
    length_mm: Decimal | None
    width_mm: Decimal | None
    height_mm: Decimal | None
    weight_g: int | None
    variants: list[Variant] = field(default_factory=list)

    def variant_for(self, finish_code: str, color: str = "") -> Variant | None:
        """The variant in this finish and colour (colours compared without case)."""
        wanted = color.casefold()
        return next(
            (
                v
                for v in self.variants
                if v.finish_code == finish_code and v.color.casefold() == wanted
            ),
            None,
        )


@dataclass(eq=False, kw_only=True)
class ProductEpoch:
    product_id: UUID
    epoch_code: str


@dataclass(eq=False, kw_only=True)
class ProductMedia:
    """An image of the gallery; ``position`` 0 is the main image.

    ``scale_code`` and ``finish_code`` say which scale or finish the photo shows, so
    the shop can switch the gallery with the customer's choice.
    """

    product_id: UUID
    asset_id: UUID
    position: int
    role: MediaRole
    alt_text: str
    scale_code: str | None
    finish_code: str | None
    color: str | None = None


@dataclass(frozen=True, slots=True)
class GalleryEntry:
    """One image of a gallery as an editor sets it (order = position)."""

    asset_id: UUID
    role: MediaRole = MediaRole.GALLERY
    alt_text: str = ""
    scale_code: str | None = None
    finish_code: str | None = None
    color: str | None = None


@dataclass(frozen=True, slots=True)
class VariantDraft:
    """The values of a new variant; SKU and EAN are assigned by the product."""

    finish: Finish
    price_cents: int
    color: str = ""
    compare_at_price_cents: int | None = None
    allow_backorder: bool = True
    lead_time_weeks: tuple[int, int] | None = None
    """Its own lead time; without one it follows the shop's (ADR 0029)."""
    active: bool = True
    preorder: bool | None = None
    """Pre-order (ADR 0041); ``None`` decides by the finish: a decal is one."""
    available_from: date | None = None


@dataclass(eq=False, kw_only=True)
class Product:
    """A product of the catalogue. The aggregate root of the catalogue module.

    Rules a product in the shop (``active``) always satisfies, checked on publishing
    and on every later change: it has a category, at least one active variant and a
    main image that is ready. The slug is fixed once the product has been published,
    because links and search engines point to it.
    """

    id: UUID
    number: int
    slug: str
    name: str
    summary: str
    description: str
    prototype: str
    primary_category_id: UUID | None
    status: ProductStatus
    published_at: datetime | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    scales: list[ProductScale] = field(default_factory=list)
    epochs: list[ProductEpoch] = field(default_factory=list)
    media: list[ProductMedia] = field(default_factory=list)
    label: ProductLabel = ProductLabel.ADP
    # Maintained by the persistence layer for optimistic locking.
    version: int = 1

    @classmethod
    def create(cls, *, number: int, name: str, slug: str, now: datetime) -> "Product":
        return cls(
            id=new_id(),
            number=number,
            slug=check_slug(slug),
            name=single_line(name, field="name", max_length=PRODUCT_NAME_MAX_LENGTH),
            summary="",
            description="",
            prototype="",
            primary_category_id=None,
            status=ProductStatus.DRAFT,
            published_at=None,
            archived_at=None,
            created_at=now,
            updated_at=now,
        )

    # --- Reading ------------------------------------------------------------------------

    @property
    def is_active(self) -> bool:
        return self.status is ProductStatus.ACTIVE

    @property
    def epoch_codes(self) -> list[str]:
        return [epoch.epoch_code for epoch in self.epochs]

    @property
    def main_image(self) -> ProductMedia | None:
        return min(self.media, key=lambda entry: entry.position, default=None)

    @property
    def gallery(self) -> list[ProductMedia]:
        return sorted(self.media, key=lambda entry: entry.position)

    @property
    def variants(self) -> list[Variant]:
        return [variant for scale in self.scales for variant in scale.variants]

    @property
    def lowest_price_cents(self) -> int | None:
        """The "from" price of the shop: the cheapest active variant."""
        return min((v.price_cents for v in self.variants if v.active), default=None)

    def scale(self, product_scale_id: UUID) -> ProductScale:
        found = next((s for s in self.scales if s.id == product_scale_id), None)
        if found is None:
            raise ProductScaleNotFoundError
        return found

    def scale_with_variant(self, variant_id: UUID) -> tuple[ProductScale, Variant]:
        for scale in self.scales:
            for variant in scale.variants:
                if variant.id == variant_id:
                    return scale, variant
        raise VariantNotFoundError

    def publish_blockers(self, *, main_image_ready: bool) -> list[PublishBlocker]:
        """Everything that keeps the product out of the shop, for a checklist."""
        blockers: list[PublishBlocker] = []
        if self.primary_category_id is None:
            blockers.append(PublishBlocker.NO_CATEGORY)
        if not any(variant.active for variant in self.variants):
            blockers.append(PublishBlocker.NO_ACTIVE_VARIANT)
        if self.main_image is None:
            blockers.append(PublishBlocker.NO_MAIN_IMAGE)
        elif not main_image_ready:
            blockers.append(PublishBlocker.MAIN_IMAGE_NOT_READY)
        return blockers

    # --- Master data ----------------------------------------------------------------------

    def change_details(
        self,
        *,
        name: Maybe[str] = UNSET,
        slug: Maybe[str] = UNSET,
        summary: Maybe[str] = UNSET,
        description: Maybe[str] = UNSET,
        prototype: Maybe[str] = UNSET,
        label: Maybe[ProductLabel] = UNSET,
        primary_category_id: Maybe[UUID | None] = UNSET,
        epoch_codes: Maybe[list[str]] = UNSET,
        now: datetime,
    ) -> None:
        """Change the texts, address, category or epochs. Codes are checked by the service."""
        if name is not UNSET:
            self.name = single_line(name, field="name", max_length=PRODUCT_NAME_MAX_LENGTH)
        if slug is not UNSET and slug != self.slug:
            if self.published_at is not None:
                raise SlugLockedError
            self.slug = check_slug(slug)
        if summary is not UNSET:
            self.summary = single_line(
                summary, field="summary", max_length=SUMMARY_MAX_LENGTH, required=False
            )
        if description is not UNSET:
            self.description = multi_line(
                description, field="description", max_length=DESCRIPTION_MAX_LENGTH
            )
        if prototype is not UNSET:
            self.prototype = single_line(
                prototype, field="prototype", max_length=PROTOTYPE_MAX_LENGTH, required=False
            )
        if label is not UNSET:
            self.label = ProductLabel(label)
        if primary_category_id is not UNSET:
            self.primary_category_id = primary_category_id
        if epoch_codes is not UNSET:
            wanted = list(dict.fromkeys(epoch_codes))
            # Keep the rows of epochs that stay, so nothing is deleted and re-inserted.
            self.epochs = [e for e in self.epochs if e.epoch_code in wanted] + [
                ProductEpoch(product_id=self.id, epoch_code=code)
                for code in wanted
                if code not in self.epoch_codes
            ]
        self._ensure_still_sellable()
        self.updated_at = now

    # --- Scales and variants --------------------------------------------------------------

    def add_scale(self, scale: Scale, dimensions: Dimensions, now: datetime) -> ProductScale:
        if any(s.scale_code == scale.code for s in self.scales):
            raise ScaleAlreadyAddedError
        product_scale = ProductScale(
            id=new_id(),
            product_id=self.id,
            scale_code=scale.code,
            length_mm=dimensions.length_mm,
            width_mm=dimensions.width_mm,
            height_mm=dimensions.height_mm,
            weight_g=dimensions.weight_g,
        )
        self.scales.append(product_scale)
        self.updated_at = now
        return product_scale

    def change_dimensions(
        self, product_scale_id: UUID, dimensions: Dimensions, now: datetime
    ) -> None:
        product_scale = self.scale(product_scale_id)
        product_scale.length_mm = dimensions.length_mm
        product_scale.width_mm = dimensions.width_mm
        product_scale.height_mm = dimensions.height_mm
        product_scale.weight_g = dimensions.weight_g
        self.updated_at = now

    def remove_scale(self, product_scale_id: UUID, now: datetime) -> None:
        """Drop a scale with its variants. Photos tagged with it lose the tag."""
        product_scale = self.scale(product_scale_id)
        self.scales.remove(product_scale)
        for entry in self.media:
            if entry.scale_code == product_scale.scale_code:
                entry.scale_code = None
        self._ensure_still_sellable()
        self.updated_at = now

    def add_variant(
        self, product_scale_id: UUID, draft: VariantDraft, *, gtin: str, now: datetime
    ) -> Variant:
        product_scale = self.scale(product_scale_id)
        if not draft.finish.offered:
            raise InvalidFieldError("finish_code", "not_offered", "no longer offered")
        color = _check_color(draft.color, colored=draft.finish.colored)
        if product_scale.variant_for(draft.finish.code, color) is not None:
            raise VariantAlreadyExistsError
        if draft.finish.colored:
            _check_colour_siblings(product_scale, draft.finish.code, color)
        check_price(draft.price_cents, draft.compare_at_price_cents)
        taken = {v.sku for v in product_scale.variants}
        sequence = 1
        while (
            sku := variant_sku(self.number, product_scale.scale_code, draft.finish, sequence)
        ) in taken:
            sequence += 1
        variant = Variant(
            id=new_id(),
            product_scale_id=product_scale.id,
            finish_code=draft.finish.code,
            color=color,
            sku=sku,
            gtin=gtin,
            price_cents=draft.price_cents,
            compare_at_price_cents=draft.compare_at_price_cents,
            allow_backorder=draft.allow_backorder,
            active=draft.active,
            created_at=now,
            updated_at=now,
        )
        variant.set_lead_time(draft.lead_time_weeks)
        variant.set_preorder(
            draft.finish.code == DECAL_FINISH if draft.preorder is None else draft.preorder,
            draft.available_from,
        )
        product_scale.variants.append(variant)
        self.updated_at = now
        return variant

    def change_variant(
        self,
        variant_id: UUID,
        *,
        price_cents: Maybe[int] = UNSET,
        compare_at_price_cents: Maybe[int | None] = UNSET,
        allow_backorder: Maybe[bool] = UNSET,
        lead_time_weeks: Maybe[tuple[int, int] | None] = UNSET,
        preorder: Maybe[bool] = UNSET,
        available_from: Maybe[date | None] = UNSET,
        active: Maybe[bool] = UNSET,
        color: Maybe[str] = UNSET,
        colored: bool = False,
        now: datetime,
    ) -> None:
        """Change what is given; a variant no longer made again loses its own lead time.

        ``colored`` says whether the variant's finish comes in colours (a kit does not).
        """
        product_scale, variant = self.scale_with_variant(variant_id)
        if color is not UNSET:
            new_color = _check_color(color, colored=colored)
            other = product_scale.variant_for(variant.finish_code, new_color)
            if other is not None and other is not variant:
                raise VariantAlreadyExistsError
            if colored:
                _check_colour_siblings(product_scale, variant.finish_code, new_color, variant)
            variant.color = new_color
        new_price = variant.price_cents if price_cents is UNSET else price_cents
        new_compare = (
            variant.compare_at_price_cents
            if compare_at_price_cents is UNSET
            else compare_at_price_cents
        )
        check_price(new_price, new_compare)
        variant.price_cents = new_price
        variant.compare_at_price_cents = new_compare
        if allow_backorder is not UNSET:
            variant.allow_backorder = allow_backorder
        variant.set_lead_time(
            variant.lead_time_weeks if lead_time_weeks is UNSET else lead_time_weeks
        )
        variant.set_preorder(
            variant.preorder if preorder is UNSET else preorder,
            variant.available_from if available_from is UNSET else available_from,
        )
        if active is not UNSET:
            variant.active = active
        variant.updated_at = now
        self._ensure_still_sellable()
        self.updated_at = now

    def remove_variant(self, variant_id: UUID, now: datetime) -> None:
        product_scale, variant = self.scale_with_variant(variant_id)
        product_scale.variants.remove(variant)
        self._ensure_still_sellable()
        self.updated_at = now

    # --- Gallery --------------------------------------------------------------------------

    def attach_image(self, asset_id: UUID, *, alt_text: str, now: datetime) -> ProductMedia:
        """Append an image to the gallery; the first one becomes the main image.

        Attaching an image that is already in the gallery changes nothing.
        """
        existing = next((m for m in self.media if m.asset_id == asset_id), None)
        if existing is not None:
            return existing
        if len(self.media) >= GALLERY_MAX_SIZE:
            raise InvalidFieldError(
                "asset_id", "gallery_full", f"at most {GALLERY_MAX_SIZE} images"
            )
        entry = ProductMedia(
            product_id=self.id,
            asset_id=asset_id,
            position=max((m.position for m in self.media), default=-1) + 1,
            role=MediaRole.GALLERY,
            alt_text=single_line(
                alt_text, field="alt_text", max_length=ALT_TEXT_MAX_LENGTH, required=False
            ),
            scale_code=None,
            finish_code=None,
            color=None,
        )
        self.media.append(entry)
        self.updated_at = now
        return entry

    def tag_image(
        self,
        asset_id: UUID,
        *,
        scale_code: str | None,
        finish_code: str | None,
        color: str,
        now: datetime,
    ) -> None:
        """Say which scale, finish and colour one image of the gallery shows."""
        entry = next((m for m in self.media if m.asset_id == asset_id), None)
        if entry is None:
            raise UnknownReferenceError("asset_id", str(asset_id))
        entry.scale_code = scale_code
        entry.finish_code = finish_code
        entry.color = normalize_color(color) or None
        self.updated_at = now

    def colored_variant(self, color: str) -> Variant | None:
        """The variant in this colour (first scale first); None if no variant has it."""
        wanted = color.strip().casefold()
        if not wanted:
            return None
        return next(
            (v for s in self.scales for v in s.variants if v.color.casefold() == wanted), None
        )

    def tag_image_by_color(self, asset_id: UUID, color: str, now: datetime) -> bool:
        """Tag an image as showing the variant of ``color``: its finish and colour, any scale.

        False (and no change) where no variant has the colour.
        """
        variant = self.colored_variant(color)
        if variant is None:
            return False
        self.tag_image(
            asset_id, scale_code=None, finish_code=variant.finish_code, color=variant.color, now=now
        )
        return True

    def arrange_gallery(
        self, entries: list[GalleryEntry], *, main_image_ready: bool, now: datetime
    ) -> None:
        """Set order, roles, alt texts and tags in one step; images left out are removed.

        Only images already in the gallery can be arranged (new ones are attached).
        ``main_image_ready`` tells whether the first entry may be shown in the shop.
        """
        current = {entry.asset_id: entry for entry in self.media}
        seen: set[UUID] = set()
        scale_codes = {s.scale_code for s in self.scales}
        for index, wanted in enumerate(entries):
            if wanted.asset_id in seen:
                raise InvalidFieldError(f"entries.{index}.asset_id", "duplicate", "listed twice")
            if wanted.asset_id not in current:
                raise UnknownReferenceError(f"entries.{index}.asset_id", str(wanted.asset_id))
            if wanted.scale_code is not None and wanted.scale_code not in scale_codes:
                raise UnknownReferenceError(f"entries.{index}.scale_code", wanted.scale_code)
            seen.add(wanted.asset_id)
        arranged: list[ProductMedia] = []
        for index, wanted in enumerate(entries):
            entry = current[wanted.asset_id]
            entry.position = index
            entry.role = wanted.role
            entry.alt_text = single_line(
                wanted.alt_text,
                field=f"entries.{index}.alt_text",
                max_length=ALT_TEXT_MAX_LENGTH,
                required=False,
            )
            entry.scale_code = wanted.scale_code
            entry.finish_code = wanted.finish_code
            entry.color = None if wanted.color is None else normalize_color(wanted.color) or None
            arranged.append(entry)
        self.media = arranged
        self._ensure_still_sellable(main_image_ready=main_image_ready)
        self.updated_at = now

    # --- Life cycle -----------------------------------------------------------------------

    def publish(self, *, main_image_ready: bool, now: datetime) -> ProductPublished:
        """Put the product into the shop (again, if it was archived)."""
        if self.is_active:
            raise InvalidProductStateError("the product is already published")
        blockers = self.publish_blockers(main_image_ready=main_image_ready)
        if blockers:
            raise ProductNotPublishableError(blockers)
        self.status = ProductStatus.ACTIVE
        # The first publication stays: "new in the shop" refers to it.
        if self.published_at is None:
            self.published_at = now
        self.archived_at = None
        self.updated_at = now
        return ProductPublished(
            aggregate_id=self.id, occurred_at=now, name=self.name, slug=self.slug
        )

    def archive(self, now: datetime) -> ProductArchived:
        """Take the product out of the shop. It stays for orders and can come back."""
        if not self.is_active:
            raise InvalidProductStateError("only published products can be archived")
        self.status = ProductStatus.ARCHIVED
        self.archived_at = now
        self.updated_at = now
        return ProductArchived(
            aggregate_id=self.id, occurred_at=now, name=self.name, slug=self.slug
        )

    def ensure_deletable(self) -> None:
        """Not while in the shop: a product there is archived first (which ends eBay too).

        Orders keep their own copy of name, price and picture, so they do not hold a
        product back; open orders and pieces that were sold do (the service checks those).
        """
        if self.status is ProductStatus.ACTIVE:
            raise ProductNotDeletableError

    @property
    def variant_ids(self) -> list[UUID]:
        return [variant.id for scale in self.scales for variant in scale.variants]

    def change_notice(self, now: datetime) -> ProductUpdated | None:
        """The event announcing a change to a product in the shop; none for drafts."""
        if not self.is_active:
            return None
        return ProductUpdated(aggregate_id=self.id, occurred_at=now, slug=self.slug)

    def _ensure_still_sellable(self, *, main_image_ready: bool = True) -> None:
        """A product in the shop must keep satisfying the rules of :meth:`publish`.

        Only changes to the gallery can affect the main image; the others pass
        ``main_image_ready`` unchanged as true.
        """
        if not self.is_active:
            return
        blockers = self.publish_blockers(main_image_ready=main_image_ready)
        if blockers:
            raise ProductNotPublishableError(blockers)


def _check_colour_siblings(
    product_scale: ProductScale, finish_code: str, color: str, variant: Variant | None = None
) -> None:
    """A finished model comes in one colour left unnamed, or in named colours: never both.

    The shop offers the named colours as a choice; a variant without a name next to them
    could not be chosen.
    """
    siblings = [
        v for v in product_scale.variants if v.finish_code == finish_code and v is not variant
    ]
    if not siblings:
        return
    if not color:
        raise InvalidFieldError("color", "required", "the other variants have colours")
    if any(not v.color for v in siblings):
        raise InvalidFieldError(
            "color", "unnamed_sibling", "name the colour of the variant without one first"
        )


def _check_color(value: str, *, colored: bool) -> str:
    color = normalize_color(value)
    if color and not colored:
        raise InvalidFieldError("color", "not_colored", "a kit comes without a colour")
    return color
