"""Request and response bodies of the catalogue API (snake_case JSON).

Prices are cents (gross). Lengths are millimetres with one decimal, sent as numbers.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from modellbahn.modules.catalog.application.scales import ScaleUsage
from modellbahn.modules.catalog.application.services import (
    Navigation,
    ProductCard,
    ProductDetails,
    ProductPage,
    References,
    StoreProduct,
)
from modellbahn.modules.catalog.domain.errors import PublishBlocker
from modellbahn.modules.catalog.domain.model import (
    ALT_TEXT_MAX_LENGTH,
    CATEGORY_NAME_MAX_LENGTH,
    COLOR_MAX_LENGTH,
    DESCRIPTION_MAX_LENGTH,
    LEAD_TIME_MAX_WEEKS,
    PRICE_MAX_CENTS,
    PRODUCT_NAME_MAX_LENGTH,
    PROTOTYPE_MAX_LENGTH,
    SCALE_NAME_MAX_LENGTH,
    SUMMARY_MAX_LENGTH,
    WEIGHT_MAX_G,
    Category,
    Dimensions,
    Epoch,
    Finish,
    GalleryEntry,
    MediaRole,
    ProductionSettings,
    ProductLabel,
    ProductScale,
    ProductStatus,
    Scale,
    Variant,
)
from modellbahn.modules.catalog.domain.text import SLUG_MAX_LENGTH
from modellbahn.modules.media.contracts.images import AssetStatus, ImageView, RenditionFormat

Slug = Annotated[
    str, Field(min_length=1, max_length=SLUG_MAX_LENGTH, examples=["stellwerk-altenau"])
]
Price = Annotated[int, Field(ge=0, le=PRICE_MAX_CENTS, examples=[4990])]
Color = Annotated[str, Field(max_length=COLOR_MAX_LENGTH, examples=["Hellblau"])]
Millimetres = Annotated[float, Field(gt=0, le=10_000, examples=[112.5])]
Grams = Annotated[int, Field(gt=0, le=WEIGHT_MAX_G)]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


LeadTimeWeeks = Annotated[int, Field(ge=1, le=LEAD_TIME_MAX_WEEKS, examples=[4])]


def _decimal(value: float | None) -> Decimal | None:
    return None if value is None else Decimal(str(round(value, 1)))


def _float(value: Decimal | None) -> float | None:
    return None if value is None else float(value)


# --- Reference data -------------------------------------------------------------------


class ScaleOut(BaseModel):
    code: str = Field(
        examples=["H0"], description="Fixed once created; part of SKUs and addresses."
    )
    name: str = Field(examples=["H0"])
    ratio: str = Field(examples=["1:87"], description="Written the German way: 1:87, 1:22,5.")
    ratio_denominator: float = Field(examples=[87])
    track_gauge_mm: float | None = Field(
        examples=[16.5], description="Null for scales without a track, e.g. road vehicles."
    )

    @classmethod
    def from_scale(cls, scale: Scale) -> Self:
        return cls(
            code=scale.code,
            name=scale.name,
            ratio=scale.ratio,
            ratio_denominator=float(scale.ratio_denominator),
            track_gauge_mm=_float(scale.track_gauge_mm),
        )


class AdminScaleOut(ScaleOut):
    product_count: int = Field(description="Products offered in it, in any state.")

    @classmethod
    def from_usage(cls, usage: ScaleUsage) -> Self:
        return cls(
            **ScaleOut.from_scale(usage.scale).model_dump(), product_count=usage.product_count
        )


class ScaleCreateIn(_Request):
    code: Annotated[str, Field(min_length=1, max_length=4, examples=["124"])]
    name: Annotated[str, Field(min_length=1, max_length=SCALE_NAME_MAX_LENGTH, examples=["1:24"])]
    ratio_denominator: Annotated[float, Field(gt=1, le=1000, examples=[24])]
    track_gauge_mm: Annotated[float, Field(gt=0, lt=1000)] | None = None


class ScalePatchIn(_Request):
    """Only the fields sent are changed; ``track_gauge_mm: null`` removes the track gauge."""

    name: Annotated[str, Field(min_length=1, max_length=SCALE_NAME_MAX_LENGTH)] | None = None
    ratio_denominator: Annotated[float, Field(gt=1, le=1000)] | None = None
    track_gauge_mm: Annotated[float, Field(gt=0, lt=1000)] | None = None


def exact_decimal(value: float) -> Decimal:
    """The number as typed (22.5 stays 22.5); the model checks the decimal places."""
    return Decimal(repr(value))


class FinishOut(BaseModel):
    code: str = Field(examples=["painted"])
    name: str = Field(examples=["Fertigmodell"])
    sku_letter: str = Field(examples=["F"])
    colored: bool = Field(description="Variants of this finish come in colours (a kit does not).")
    offered: bool = Field(description="False: no new variants; old ones stay (primed).")

    @classmethod
    def from_finish(cls, finish: Finish) -> Self:
        return cls(
            code=finish.code,
            name=finish.name,
            sku_letter=finish.sku_letter,
            colored=finish.colored,
            offered=finish.offered,
        )


class EpochOut(BaseModel):
    code: str = Field(examples=["III"])
    name: str = Field(examples=["Epoche III"])
    period: str = Field(examples=["1949–1970"])  # noqa: RUF001 - the typographic dash

    @classmethod
    def from_epoch(cls, epoch: Epoch) -> Self:
        return cls(code=epoch.code, name=epoch.name, period=epoch.period)


class ReferencesOut(BaseModel):
    """Scales, finishes and epochs, each in display order."""

    scales: list[ScaleOut]
    finishes: list[FinishOut]
    epochs: list[EpochOut]

    @classmethod
    def from_references(cls, references: References) -> Self:
        return cls(
            scales=[ScaleOut.from_scale(s) for s in references.scales],
            finishes=[FinishOut.from_finish(f) for f in references.finishes],
            epochs=[EpochOut.from_epoch(e) for e in references.epochs],
        )


class ProductionOut(BaseModel):
    """The shop's lead time for pieces made again (ADR 0029)."""

    default_lead_time_min_weeks: int = Field(examples=[2])
    default_lead_time_max_weeks: int = Field(examples=[4])

    @classmethod
    def from_settings(cls, settings: ProductionSettings) -> Self:
        return cls(
            default_lead_time_min_weeks=settings.default_lead_time_min_weeks,
            default_lead_time_max_weeks=settings.default_lead_time_max_weeks,
        )


class ProductionIn(_Request):
    default_lead_time_min_weeks: LeadTimeWeeks
    default_lead_time_max_weeks: LeadTimeWeeks


# --- Categories -----------------------------------------------------------------------


class CategoryOut(BaseModel):
    id: UUID
    parent_id: UUID | None
    slug: str
    name: str
    position: int

    @classmethod
    def from_category(cls, category: Category) -> Self:
        return cls(
            id=category.id,
            parent_id=category.parent_id,
            slug=category.slug,
            name=category.name,
            position=category.position,
        )


class CategoryCreateIn(_Request):
    name: Annotated[str, Field(min_length=1, max_length=CATEGORY_NAME_MAX_LENGTH)]
    # Derived from the name when left out.
    slug: Slug | None = None
    parent_id: UUID | None = None
    position: Annotated[int, Field(ge=0)] | None = None


class CategoryPatchIn(_Request):
    """Only the fields sent are changed; ``parent_id: null`` moves to the top level."""

    name: Annotated[str, Field(min_length=1, max_length=CATEGORY_NAME_MAX_LENGTH)] | None = None
    slug: Slug | None = None
    parent_id: UUID | None = None
    position: Annotated[int, Field(ge=0)] | None = None


# --- Images ---------------------------------------------------------------------------


class ImageRenditionOut(BaseModel):
    name: str = Field(examples=["md"])
    format: RenditionFormat
    width: int
    height: int
    url: str


class ImageOut(BaseModel):
    """A ready image: placeholder, dominant colour and every rendered size."""

    asset_id: UUID
    width: int
    height: int
    dominant_color: str = Field(examples=["#c8c8be"])
    lqip: str
    renditions: list[ImageRenditionOut]

    @classmethod
    def from_view(cls, view: ImageView) -> Self | None:
        if view.width is None or view.height is None or view.lqip is None:
            return None
        return cls(
            asset_id=view.asset_id,
            width=view.width,
            height=view.height,
            dominant_color=view.dominant_color or "#ecece8",
            lqip=view.lqip,
            renditions=[_rendition(r) for r in view.renditions],
        )


class AdminImageOut(BaseModel):
    """An image in any state; facts and sizes follow once it is ready."""

    asset_id: UUID
    status: AssetStatus
    filename: str
    failure_code: str | None
    width: int | None
    height: int | None
    dominant_color: str | None
    lqip: str | None
    renditions: list[ImageRenditionOut]
    # May the photo studio finish this photo, and do the sizes show its version?
    studio: bool
    studio_applied: bool

    @classmethod
    def from_view(cls, view: ImageView) -> Self:
        return cls(
            studio=view.studio,
            studio_applied=view.studio_applied,
            asset_id=view.asset_id,
            status=view.status,
            filename=view.filename,
            failure_code=None if view.failure_code is None else view.failure_code.value,
            width=view.width,
            height=view.height,
            dominant_color=view.dominant_color,
            lqip=view.lqip,
            renditions=[_rendition(r) for r in view.renditions],
        )


def _rendition(rendition: object) -> ImageRenditionOut:
    return ImageRenditionOut.model_validate(rendition, from_attributes=True)


# --- Products (admin) -----------------------------------------------------------------


class VariantOut(BaseModel):
    id: UUID
    finish_code: str
    color: str = Field(description="Empty for a kit or a finished model in one colour.")
    sku: str = Field(examples=["MB-000042-H0-F"])
    gtin: str = Field(examples=["2000000000428"])
    price_cents: int
    compare_at_price_cents: int | None
    allow_backorder: bool = Field(
        description="Made again: sold beyond the stock, the workshop makes the rest within "
        "the lead time (ADR 0029); otherwise sold out when the shelves are empty."
    )
    lead_time_min_weeks: int | None = Field(
        description="Its own lead time; null follows the shop's (`/catalog/production`)."
    )
    lead_time_max_weeks: int | None
    preorder: bool = Field(
        default=False,
        description='Pre-order beyond the stock: the shop says "Vorbestellen" (ADR 0041).',
    )
    available_from: date | None = Field(
        default=None, description="Expected shipping day of a pre-order; null shows weeks."
    )
    active: bool

    @classmethod
    def from_variant(cls, variant: Variant) -> Self:
        return cls(
            id=variant.id,
            finish_code=variant.finish_code,
            color=variant.color,
            sku=variant.sku,
            gtin=variant.gtin,
            price_cents=variant.price_cents,
            compare_at_price_cents=variant.compare_at_price_cents,
            allow_backorder=variant.allow_backorder,
            lead_time_min_weeks=variant.lead_time_min_weeks,
            lead_time_max_weeks=variant.lead_time_max_weeks,
            preorder=variant.preorder,
            available_from=variant.available_from,
            active=variant.active,
        )


class ProductScaleOut(BaseModel):
    id: UUID
    scale_code: str
    length_mm: float | None
    width_mm: float | None
    height_mm: float | None
    weight_g: int | None
    variants: list[VariantOut]

    @classmethod
    def from_scale(cls, product_scale: ProductScale) -> Self:
        return cls(
            id=product_scale.id,
            scale_code=product_scale.scale_code,
            length_mm=_float(product_scale.length_mm),
            width_mm=_float(product_scale.width_mm),
            height_mm=_float(product_scale.height_mm),
            weight_g=product_scale.weight_g,
            variants=[VariantOut.from_variant(v) for v in product_scale.variants],
        )


class GalleryItemOut(BaseModel):
    asset_id: UUID
    position: int
    role: MediaRole
    alt_text: str
    scale_code: str | None
    finish_code: str | None
    color: str | None
    # Null only if the media module no longer knows the asset.
    image: AdminImageOut | None


class ProductOut(BaseModel):
    """A product as the admin area edits it. ``version`` is also sent as ETag."""

    id: UUID
    number: int
    slug: str
    name: str
    summary: str
    description: str
    prototype: str
    label: ProductLabel
    primary_category_id: UUID | None
    status: ProductStatus
    published_at: datetime | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    version: int
    epoch_codes: list[str]
    scales: list[ProductScaleOut]
    media: list[GalleryItemOut]
    # Empty when the product may go into (or stay in) the shop.
    publish_blockers: list[PublishBlocker]

    @classmethod
    def from_details(cls, details: ProductDetails) -> Self:
        product = details.product
        return cls(
            id=product.id,
            number=product.number,
            slug=product.slug,
            name=product.name,
            summary=product.summary,
            description=product.description,
            prototype=product.prototype,
            label=product.label,
            primary_category_id=product.primary_category_id,
            status=product.status,
            published_at=product.published_at,
            archived_at=product.archived_at,
            created_at=product.created_at,
            updated_at=product.updated_at,
            version=product.version,
            epoch_codes=product.epoch_codes,
            scales=[ProductScaleOut.from_scale(s) for s in product.scales],
            media=[
                GalleryItemOut(
                    asset_id=entry.asset_id,
                    position=entry.position,
                    role=entry.role,
                    alt_text=entry.alt_text,
                    scale_code=entry.scale_code,
                    finish_code=entry.finish_code,
                    color=entry.color,
                    image=None
                    if entry.asset_id not in details.images
                    else AdminImageOut.from_view(details.images[entry.asset_id]),
                )
                for entry in product.gallery
            ],
            publish_blockers=details.blockers,
        )


class ProductListItemOut(BaseModel):
    id: UUID
    number: int
    slug: str
    name: str
    status: ProductStatus
    published_at: datetime | None
    updated_at: datetime
    scale_codes: list[str]
    variant_count: int
    # Lowest price of the active variants; null without any.
    price_from_cents: int | None
    main_image: AdminImageOut | None

    @classmethod
    def from_card(cls, card: ProductCard) -> Self:
        product = card.product
        return cls(
            id=product.id,
            number=product.number,
            slug=product.slug,
            name=product.name,
            status=product.status,
            published_at=product.published_at,
            updated_at=product.updated_at,
            scale_codes=[s.scale_code for s in product.scales],
            variant_count=len(product.variants),
            price_from_cents=_price_from(product.variants),
            main_image=None
            if card.main_image is None
            else AdminImageOut.from_view(card.main_image),
        )


class ProductPageOut(BaseModel):
    items: list[ProductListItemOut]
    # Pass as ``cursor`` for the next page; null on the last one.
    next_cursor: str | None

    @classmethod
    def from_page(cls, page: ProductPage) -> Self:
        return cls(
            items=[ProductListItemOut.from_card(c) for c in page.items],
            next_cursor=page.next_cursor,
        )


def _price_from(variants: list[Variant]) -> int | None:
    return min((v.price_cents for v in variants if v.active), default=None)


class ProductCreateIn(_Request):
    name: Annotated[str, Field(min_length=1, max_length=PRODUCT_NAME_MAX_LENGTH)]
    # Derived from the name when left out.
    slug: Slug | None = None


class QuickEntryIn(_Request):
    """One model off the shelf: an existing product (a draft, say) or a new one by name."""

    product_id: UUID | None = Field(default=None, description="Left out: a new product.")
    name: Annotated[str, Field(min_length=1, max_length=PRODUCT_NAME_MAX_LENGTH)] | None = None
    category_id: UUID | None = Field(
        default=None, description="For a new product, or one that has no category yet."
    )
    scale_code: str = Field(examples=["H0"])
    finish_code: str = Field(examples=["painted"])
    color: Color = ""
    price_cents: Price = Field(description="Also the new price of a variant that exists.")
    allow_backorder: bool = Field(default=True, description="Made again, in the shop's lead time.")
    asset_id: UUID | None = Field(
        default=None, description="An uploaded photo: joins the gallery, tagged with the variant."
    )


class QuickEntryOut(BaseModel):
    product: ProductOut
    variant: VariantOut
    new_product: bool
    new_variant: bool


class ProductPatchIn(_Request):
    """Only the fields sent are changed; ``primary_category_id: null`` removes the category."""

    name: Annotated[str, Field(min_length=1, max_length=PRODUCT_NAME_MAX_LENGTH)] | None = None
    slug: Slug | None = None
    summary: Annotated[str, Field(max_length=SUMMARY_MAX_LENGTH)] | None = None
    description: Annotated[str, Field(max_length=DESCRIPTION_MAX_LENGTH)] | None = None
    prototype: Annotated[str, Field(max_length=PROTOTYPE_MAX_LENGTH)] | None = None
    label: ProductLabel | None = None
    primary_category_id: UUID | None = None
    epoch_codes: Annotated[list[str], Field(max_length=10)] | None = None


class DimensionsIn(_Request):
    """Size and weight of the model in this scale; null where unknown."""

    length_mm: Millimetres | None = None
    width_mm: Millimetres | None = None
    height_mm: Millimetres | None = None
    weight_g: Grams | None = None

    def to_dimensions(self) -> Dimensions:
        return Dimensions(
            length_mm=_decimal(self.length_mm),
            width_mm=_decimal(self.width_mm),
            height_mm=_decimal(self.height_mm),
            weight_g=self.weight_g,
        )


class ProductScaleIn(DimensionsIn):
    scale_code: str = Field(examples=["H0"])


class VariantCreateIn(_Request):
    finish_code: str = Field(examples=["painted"])
    color: Color = Field(default="", description="Only for a finished model; empty for a kit.")
    price_cents: Price
    # A former price, shown struck through; must be above the price.
    compare_at_price_cents: Price | None = None
    allow_backorder: bool = Field(default=True, description="Made again (ADR 0029).")
    lead_time_min_weeks: LeadTimeWeeks | None = Field(
        default=None, description="Its own lead time; left out follows the shop's."
    )
    lead_time_max_weeks: LeadTimeWeeks | None = Field(
        default=None, description="Defaults to the minimum."
    )
    preorder: bool | None = Field(
        default=None, description="Pre-order (ADR 0041); left out: only a decal is one."
    )
    available_from: date | None = Field(
        default=None, description="Expected shipping day of a pre-order."
    )
    active: bool = True

    def lead_time_weeks(self) -> tuple[int, int] | None:
        return _lead_time(self.lead_time_min_weeks, self.lead_time_max_weeks)


class VariantPatchIn(_Request):
    """Only the fields sent are changed; ``lead_time_min_weeks: null`` lets the variant
    follow the shop's lead time; ``allow_backorder: false`` drops its own."""

    price_cents: Price | None = None
    compare_at_price_cents: Price | None = None
    allow_backorder: bool | None = None
    lead_time_min_weeks: LeadTimeWeeks | None = None
    lead_time_max_weeks: LeadTimeWeeks | None = None
    preorder: bool | None = None
    available_from: date | None = Field(
        default=None, description="null removes the date; the shop then shows weeks."
    )
    active: bool | None = None
    color: Color | None = Field(default=None, description="Empty removes the colour.")

    def lead_time_weeks(self) -> tuple[int, int] | None:
        return _lead_time(self.lead_time_min_weeks, self.lead_time_max_weeks)


def _lead_time(shortest: int | None, longest: int | None) -> tuple[int, int] | None:
    if shortest is None:
        return None
    return shortest, longest if longest is not None else shortest


class GalleryAttachIn(_Request):
    asset_id: UUID
    alt_text: Annotated[str, Field(max_length=ALT_TEXT_MAX_LENGTH)] = ""
    color: Color = Field(
        default="",
        description="The colour the photo shows: it is tagged with the variant of that "
        "colour, so the shop shows it for that colour. Ignored if no variant has it.",
    )


class GalleryEntryIn(_Request):
    asset_id: UUID
    role: MediaRole = MediaRole.GALLERY
    alt_text: Annotated[str, Field(max_length=ALT_TEXT_MAX_LENGTH)] = ""
    scale_code: str | None = None
    finish_code: str | None = None
    color: Color | None = None

    def to_entry(self) -> GalleryEntry:
        return GalleryEntry(
            asset_id=self.asset_id,
            role=self.role,
            alt_text=self.alt_text,
            scale_code=self.scale_code,
            finish_code=self.finish_code,
            color=self.color,
        )


class GalleryIn(_Request):
    """The whole gallery in order; the first image is the main image."""

    entries: Annotated[list[GalleryEntryIn], Field(max_length=40)]


# --- The shop -------------------------------------------------------------------------


class NavigationScaleOut(ScaleOut):
    product_count: int = Field(description="Products in the shop in this scale.")


class NavigationCategoryOut(CategoryOut):
    product_counts: dict[str, int] = Field(
        description=(
            "Products in the shop directly in this category, per scale code; scales "
            "without any are left out. Add the subcategories for the whole branch."
        ),
        examples=[{"H0": 4, "N": 1}],
    )


class NavigationOut(BaseModel):
    """Categories (flat, with ``parent_id``), scales by size and the other reference
    data, with how many products each choice shows."""

    categories: list[NavigationCategoryOut]
    scales: list[NavigationScaleOut]
    finishes: list[FinishOut]
    epochs: list[EpochOut]

    @classmethod
    def from_navigation(cls, navigation: Navigation) -> Self:
        references = navigation.references
        return cls(
            categories=[
                NavigationCategoryOut(
                    **CategoryOut.from_category(category).model_dump(),
                    product_counts=navigation.category_counts(category.id),
                )
                for category in navigation.categories
            ],
            scales=[
                NavigationScaleOut(
                    **ScaleOut.from_scale(scale).model_dump(),
                    product_count=navigation.scale_count(scale.code),
                )
                for scale in references.scales
            ],
            finishes=[FinishOut.from_finish(f) for f in references.finishes if f.offered],
            epochs=[EpochOut.from_epoch(e) for e in references.epochs],
        )


class StoreProductCardOut(BaseModel):
    slug: str
    number: int
    name: str
    summary: str
    label: ProductLabel
    # Scales with at least one variant for sale, in display order.
    scale_codes: list[str]
    # Finishes for sale (kit, finished model), in display order; shown on the photo.
    # Empty for decals, which are neither.
    finish_codes: list[str]
    price_from_cents: int | None
    # False when every variant left after the filters costs the same: no "ab" before it.
    price_varies: bool
    image: ImageOut | None


class StoreProductPageOut(BaseModel):
    items: list[StoreProductCardOut]
    next_cursor: str | None

    @classmethod
    def from_page(
        cls,
        page: ProductPage,
        *,
        scale_order: list[str],
        finish_order: list[str],
        scale_code: str | None = None,
        finish_code: str | None = None,
        decal_category_ids: frozenset[UUID] = frozenset(),
    ) -> Self:
        """Cards of a page; with a scale (and finish), the price is that of the choice.

        A decal shows no finish: it is no kit, even if its variants are kept as one.
        """
        items: list[StoreProductCardOut] = []
        for card in page.items:
            product = card.product
            on_sale = {s.scale_code for s in product.scales if any(v.active for v in s.variants)}
            # In a scale's catalogue the card shows what that scale costs, not a cheaper one.
            variants = [
                v
                for s in product.scales
                if scale_code is None or s.scale_code == scale_code
                for v in s.variants
            ] or product.variants
            decal = product.primary_category_id in decal_category_ids
            finishes = set() if decal else {v.finish_code for v in variants if v.active}
            priced = [v for v in variants if finish_code is None or v.finish_code == finish_code]
            prices = {v.price_cents for v in priced or variants if v.active}
            items.append(
                StoreProductCardOut(
                    slug=product.slug,
                    number=product.number,
                    name=product.name,
                    summary=product.summary,
                    label=product.label,
                    scale_codes=[code for code in scale_order if code in on_sale],
                    finish_codes=[code for code in finish_order if code in finishes],
                    price_from_cents=min(prices, default=None),
                    price_varies=len(prices) > 1,
                    image=None if card.main_image is None else ImageOut.from_view(card.main_image),
                )
            )
        return cls(items=items, next_cursor=page.next_cursor)


class StoreVariantOut(BaseModel):
    id: UUID
    finish_code: str
    color: str
    sku: str
    price_cents: int
    compare_at_price_cents: int | None


class KitPartOut(BaseModel):
    """A part in the kit: so many of it, with its photo rendered from the STL if there is one."""

    name: str
    quantity: int
    image: ImageOut | None


class StoreScaleOut(BaseModel):
    code: str
    name: str
    ratio: str
    track_gauge_mm: float | None
    length_mm: float | None
    width_mm: float | None
    height_mm: float | None
    weight_g: int | None
    variants: list[StoreVariantOut]
    kit_parts: list[KitPartOut] = Field(
        default_factory=list,
        description="What one kit holds (the bill of materials); empty while it has none.",
    )


class StoreGalleryItemOut(BaseModel):
    image: ImageOut
    alt_text: str
    role: MediaRole
    scale_code: str | None
    finish_code: str | None
    color: str | None


class CategoryRefOut(BaseModel):
    slug: str
    name: str


class StoreProductOut(BaseModel):
    """A product page: scales and finishes for sale, gallery of ready images."""

    slug: str
    number: int
    name: str
    summary: str
    description: str
    prototype: str
    label: ProductLabel = Field(description="adp's own model or a partner label's.")
    category_path: list[CategoryRefOut]
    epochs: list[EpochOut]
    scales: list[StoreScaleOut]
    finishes: list[FinishOut]
    gallery: list[StoreGalleryItemOut]
    published_at: datetime | None

    @classmethod
    def from_store_product(cls, found: StoreProduct) -> Self:
        product, references = found.product, found.references
        by_code = {s.scale_code: s for s in product.scales}
        scales: list[StoreScaleOut] = []
        for scale in references.scales:
            product_scale = by_code.get(scale.code)
            if product_scale is None:
                continue
            on_sale = [v for v in product_scale.variants if v.active]
            if not on_sale:
                continue
            finish_order = {f.code: f.position for f in references.finishes}
            on_sale.sort(key=lambda v: (finish_order.get(v.finish_code, 0), v.color.casefold()))
            scales.append(
                StoreScaleOut(
                    code=scale.code,
                    name=scale.name,
                    ratio=scale.ratio,
                    track_gauge_mm=_float(scale.track_gauge_mm),
                    length_mm=_float(product_scale.length_mm),
                    width_mm=_float(product_scale.width_mm),
                    height_mm=_float(product_scale.height_mm),
                    weight_g=product_scale.weight_g,
                    kit_parts=[
                        KitPartOut(
                            name=line.name,
                            quantity=line.quantity,
                            image=_kit_photo(found.images, line.photo_asset_id),
                        )
                        for line in found.kits.get(scale.code, [])
                    ],
                    variants=[
                        StoreVariantOut(
                            id=v.id,
                            finish_code=v.finish_code,
                            color=v.color,
                            sku=v.sku,
                            price_cents=v.price_cents,
                            compare_at_price_cents=v.compare_at_price_cents,
                        )
                        for v in on_sale
                    ],
                )
            )
        gallery: list[StoreGalleryItemOut] = []
        for entry in product.gallery:
            view = found.images.get(entry.asset_id)
            image = None if view is None else ImageOut.from_view(view)
            if image is not None:
                gallery.append(
                    StoreGalleryItemOut(
                        image=image,
                        alt_text=entry.alt_text or product.name,
                        role=entry.role,
                        scale_code=entry.scale_code,
                        finish_code=entry.finish_code,
                        color=entry.color,
                    )
                )
        epochs = [e for e in references.epochs if e.code in product.epoch_codes]
        return cls(
            slug=product.slug,
            number=product.number,
            name=product.name,
            summary=product.summary,
            description=product.description,
            prototype=product.prototype,
            label=product.label,
            category_path=[CategoryRefOut(slug=c.slug, name=c.name) for c in found.category_path],
            epochs=[EpochOut.from_epoch(e) for e in epochs],
            scales=scales,
            finishes=[FinishOut.from_finish(f) for f in references.finishes if f.offered],
            gallery=gallery,
            published_at=product.published_at,
        )


class PublishedProductOut(BaseModel):
    id: UUID
    name: str
    slug: str


class PublishedOut(BaseModel):
    """The drafts that went into the shop; the others still lack something."""

    published: list[PublishedProductOut]


def _kit_photo(images: dict[UUID, ImageView], asset_id: UUID | None) -> ImageOut | None:
    view = None if asset_id is None else images.get(asset_id)
    return None if view is None else ImageOut.from_view(view)
