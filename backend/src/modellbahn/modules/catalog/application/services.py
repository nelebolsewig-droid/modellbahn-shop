"""Catalogue use cases: categories, products with scales and variants, galleries, the shop.

Every public method runs in its own unit of work. Changes to a product lock its row
and compare the version the client read (``expected_version``, from ``If-Match``),
so two people editing the same product cannot overwrite each other unnoticed.
"""

from collections.abc import Awaitable, Callable, Collection
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from typing import Final
from uuid import UUID

import structlog

from modellbahn.modules.catalog.application.cursors import decode_cursor, encode_cursor
from modellbahn.modules.catalog.application.ports import (
    Article,
    CatalogUnitOfWork,
    KitLine,
    ProductCursor,
    ProductOrder,
    ProductQuery,
)
from modellbahn.modules.catalog.domain.errors import (
    CategoryCycleError,
    CategoryNotFoundError,
    InvalidFieldError,
    ProductHasHistoryError,
    ProductInOpenOrdersError,
    ProductNotDraftError,
    ProductNotFoundError,
    ProductNotPublishableError,
    ProductOnMarketplaceError,
    ProductScaleHasBomError,
    ProductScaleNotFoundError,
    PublishBlocker,
    ScaleAlreadyAddedError,
    SlugTakenError,
    UnknownReferenceError,
    VariantAlreadyExistsError,
    VariantHasUnitsError,
    VariantNotFoundError,
    VersionMismatchError,
)
from modellbahn.modules.catalog.domain.model import (
    UNSET,
    Category,
    Dimensions,
    Epoch,
    Finish,
    GalleryEntry,
    Maybe,
    Product,
    ProductionSettings,
    ProductLabel,
    ProductScale,
    ProductStatus,
    Scale,
    Variant,
    VariantDraft,
    internal_gtin,
    normalize_color,
)
from modellbahn.modules.catalog.domain.text import check_slug, slugify
from modellbahn.modules.media.contracts.images import AssetStatus, ImageView
from modellbahn.platform.clock import Clock
from modellbahn.platform.events import DomainEvent
from modellbahn.platform.uow import (
    ConcurrentUpdateError,
    ForeignKeyViolationError,
    UniqueViolationError,
)

type UnitOfWorkFactory = Callable[[], CatalogUnitOfWork]
type ProductChange = Callable[[CatalogUnitOfWork, Product, datetime], Awaitable[list[DomainEvent]]]

_logger = structlog.get_logger(__name__)

ADMIN_PAGE_MAX: Final = 100
STORE_PAGE_MAX: Final = 48
# Every product at once, for maintenance over the whole catalogue (a few hundred models).
_ALL_PRODUCTS: Final = 10_000
# Images that may join a gallery: the upload is complete (processing may still run).
_ATTACHABLE: Final = frozenset({AssetStatus.UPLOADED, AssetStatus.READY})
# Unique constraints that stand for a rule of the model.
_UNITS_OF_VARIANT: Final = "fk_units_variant_id_variants"
_BOM_OF_PRODUCT_SCALE: Final = "fk_boms_product_scale_id_scale_code_product_scales"
_UNIQUE_RULES: Final[dict[str, type[Exception]]] = {
    "uq_products_slug": SlugTakenError,
    "uq_categories_slug": SlugTakenError,
    "uq_product_scales_product_id_scale_code": ScaleAlreadyAddedError,
    "uq_variants_product_scale_id_finish_code_color": VariantAlreadyExistsError,
}


DECALS_SLUG: Final = "decals"
"""The root category of the decals (the shop lists them beside the models)."""


@dataclass(frozen=True, slots=True)
class References:
    """Scales, finishes and epochs, each in display order."""

    scales: list[Scale]
    finishes: list[Finish]
    epochs: list[Epoch]

    def scale(self, code: str, *, field: str = "scale_code") -> Scale:
        found = next((s for s in self.scales if s.code == code), None)
        if found is None:
            raise UnknownReferenceError(field, code)
        return found

    def finish(self, code: str, *, field: str = "finish_code") -> Finish:
        found = next((f for f in self.finishes if f.code == code), None)
        if found is None:
            raise UnknownReferenceError(field, code)
        return found

    def check_epochs(self, codes: Collection[str], *, field: str = "epoch_codes") -> None:
        known = {epoch.code for epoch in self.epochs}
        for code in codes:
            if code not in known:
                raise UnknownReferenceError(field, code)


@dataclass(frozen=True, slots=True)
class ProductDetails:
    """A product with the images of its gallery and what keeps it out of the shop."""

    product: Product
    images: dict[UUID, ImageView]
    blockers: list[PublishBlocker]


@dataclass(frozen=True, slots=True)
class QuickEntry:
    """What one quick entry left behind: the product, the variant, and what was new."""

    details: ProductDetails
    variant: Variant
    new_product: bool
    new_variant: bool


@dataclass(frozen=True, slots=True)
class ProductCard:
    """A product in a list, with its main image (if the media module has it)."""

    product: Product
    main_image: ImageView | None


@dataclass(frozen=True, slots=True)
class ProductPage:
    items: list[ProductCard]
    next_cursor: str | None


@dataclass(frozen=True, slots=True)
class Navigation:
    """What the shop's menus need, with how many products each choice would show."""

    categories: list[Category]
    references: References
    # Products in the shop per (category, scale code), in that category itself only.
    offered: dict[tuple[UUID, str], int]

    def scale_count(self, scale_code: str) -> int:
        """Products in the shop in this scale (each product has exactly one category)."""
        return sum(n for (_, code), n in self.offered.items() if code == scale_code)

    def category_counts(self, category_id: UUID) -> dict[str, int]:
        """Products directly in this category, per scale code."""
        return {code: n for (cid, code), n in self.offered.items() if cid == category_id}


@dataclass(frozen=True, slots=True)
class StoreProduct:
    """A product in the shop: ready images only, and the path of its category."""

    product: Product
    images: dict[UUID, ImageView]
    category_path: list[Category]
    references: References
    kits: dict[str, list[KitLine]] = field(default_factory=dict)
    """What one kit holds, per scale code: the bill of materials, part photos in ``images``."""


class CatalogService:
    """The catalogue module's use cases, independent of HTTP."""

    def __init__(self, *, uow_factory: UnitOfWorkFactory, clock: Clock) -> None:
        self._uow = uow_factory
        self._clock = clock

    # --- Reference data and navigation --------------------------------------------------

    async def references(self) -> References:
        async with self._uow() as uow:
            return await _references(uow)

    async def decal_category_ids(self) -> frozenset[UUID]:
        """The decals' branch: decals are sold as they are, never as a kit or finished model."""
        async with self._uow() as uow:
            everything = await uow.categories.all()
        root = next((c for c in everything if c.slug == DECALS_SLUG), None)
        return frozenset() if root is None else _subtree(everything, root.id)

    async def production(self) -> ProductionSettings:
        """The shop's lead time for pieces made again (ADR 0029)."""
        async with self._uow() as uow:
            return await uow.references.production_settings()

    async def change_default_lead_time(
        self, lead_time_weeks: tuple[int, int]
    ) -> ProductionSettings:
        """Every variant made again without its own lead time follows it from now on."""
        async with self._uow() as uow:
            settings = await uow.references.production_settings(for_update=True)
            settings.change_default_lead_time(lead_time_weeks, self._clock.now())
            await uow.references.save_production_settings(settings)
            await uow.commit()
        _logger.info("catalog.lead_time.changed", weeks=list(settings.default_lead_time_weeks))
        return settings

    async def articles(self) -> list[Article]:
        """The article list for the till: every variant with EAN, article number and price."""
        async with self._uow() as uow:
            return await uow.products.articles()

    async def navigation(self) -> Navigation:
        async with self._uow() as uow:
            return Navigation(
                categories=await uow.categories.all(),
                references=await _references(uow),
                offered=await uow.products.offered_counts(),
            )

    # --- Categories ---------------------------------------------------------------------

    async def list_categories(self) -> list[Category]:
        async with self._uow() as uow:
            return await uow.categories.all()

    async def create_category(
        self,
        *,
        name: str,
        slug: str | None = None,
        parent_id: UUID | None = None,
        position: int | None = None,
    ) -> Category:
        now = self._clock.now()
        async with self._uow() as uow:
            existing = await uow.categories.all()
            if parent_id is not None and not any(c.id == parent_id for c in existing):
                raise UnknownReferenceError("parent_id", str(parent_id))
            address = check_slug(slug) if slug is not None else slugify(name)
            if await uow.categories.slug_taken(address):
                raise SlugTakenError
            siblings = [c for c in existing if c.parent_id == parent_id]
            category = Category.create(
                name=name,
                slug=address,
                parent_id=parent_id,
                position=len(siblings) if position is None else position,
                now=now,
            )
            uow.categories.add(category)
            await _commit(uow)
            return category

    async def change_category(
        self,
        category_id: UUID,
        *,
        name: Maybe[str] = UNSET,
        slug: Maybe[str] = UNSET,
        parent_id: Maybe[UUID | None] = UNSET,
        position: Maybe[int] = UNSET,
    ) -> Category:
        async with self._uow() as uow:
            category = await uow.categories.get(category_id, for_update=True)
            if category is None:
                raise CategoryNotFoundError
            if parent_id is not UNSET and parent_id is not None:
                _check_no_cycle(await uow.categories.all(), category_id, parent_id)
            if (
                slug is not UNSET
                and slug != category.slug
                and await uow.categories.slug_taken(slug, except_id=category_id)
            ):
                raise SlugTakenError
            category.change(
                name=name, slug=slug, parent_id=parent_id, position=position, now=self._clock.now()
            )
            await _commit(uow)
            return category

    # --- Products: reading --------------------------------------------------------------

    async def get_product(self, product_id: UUID) -> ProductDetails:
        async with self._uow() as uow:
            product = await uow.products.get(product_id)
            if product is None:
                raise ProductNotFoundError
            return await _details(uow, product)

    async def list_products(
        self,
        *,
        status: ProductStatus | None = None,
        text: str | None = None,
        category_slug: str | None = None,
        exclude_category_slug: str | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> ProductPage:
        """Products for the Stellwerk, newest first.

        ``category_slug`` keeps one branch (an unknown slug keeps nothing),
        ``exclude_category_slug`` leaves one out (an unknown slug leaves out nothing): the
        decals and the models are listed apart.
        """
        async with self._uow() as uow:
            category_ids: frozenset[UUID] | None = None
            excluded_ids: frozenset[UUID] | None = None
            if category_slug is not None or exclude_category_slug is not None:
                everything = await uow.categories.all()
                by_slug = {c.slug: c for c in everything}
                if category_slug is not None:
                    kept = by_slug.get(category_slug)
                    category_ids = frozenset() if kept is None else _subtree(everything, kept.id)
                if exclude_category_slug is not None and exclude_category_slug in by_slug:
                    excluded_ids = _subtree(everything, by_slug[exclude_category_slug].id)
            query = ProductQuery(
                order=ProductOrder.CREATED,
                limit=min(limit, ADMIN_PAGE_MAX),
                statuses=None if status is None else frozenset({status}),
                category_ids=category_ids,
                excluded_category_ids=excluded_ids,
                text=text or None,
                after=None if cursor is None else decode_cursor(cursor),
            )
            return await _page(uow, query)

    # --- Products: changing -------------------------------------------------------------

    async def find_product(self, slug: str) -> Product | None:
        """The product at this address, whatever its state (for imports)."""
        async with self._uow() as uow:
            return await uow.products.get_by_slug(slug)

    async def create_product(self, *, name: str, slug: str | None = None) -> ProductDetails:
        now = self._clock.now()
        async with self._uow() as uow:
            product = await _new_product(uow, name=name, slug=slug, now=now)
            await _commit(uow)
            return await _details(uow, product)

    async def quick_entry(
        self,
        *,
        product_id: UUID | None,
        name: str | None,
        category_id: UUID | None,
        scale_code: str,
        finish_code: str,
        color: str,
        price_cents: int,
        allow_backorder: bool = True,
        asset_id: UUID | None = None,
        drafts_only: bool = False,
    ) -> QuickEntry:
        """One model off the shelf in one step, for the quick entry on the phone.

        Takes an existing product (a draft from the stock photos, say) or creates one
        named ``name``; adds the scale and the variant in this finish and colour if they
        are missing, sets the price, and puts the photo into the gallery, tagged with
        scale, finish and colour. The product stays as it was (a draft stays a draft).
        """
        now = self._clock.now()
        async with self._uow() as uow:
            references = await _references(uow)
            scale = references.scale(scale_code)
            finish = references.finish(finish_code)
            if product_id is not None:
                product = await uow.products.get(product_id, for_update=True)
                if product is None:
                    raise ProductNotFoundError
                if drafts_only and product.status is not ProductStatus.DRAFT:
                    raise ProductNotDraftError
                new_product = False
            else:
                if not name or not name.strip():
                    raise InvalidFieldError("name", "required", "a new product needs a name")
                product = await _new_product(uow, name=name, slug=None, now=now)
                new_product = True
            if category_id is not None and product.primary_category_id is None:
                if await uow.categories.get(category_id) is None:
                    raise UnknownReferenceError("category_id", str(category_id))
                product.change_details(primary_category_id=category_id, now=now)
            product_scale = next(
                (s for s in product.scales if s.scale_code == scale.code), None
            ) or product.add_scale(scale, Dimensions(), now)
            variant = product_scale.variant_for(finish.code, normalize_color(color))
            unnamed = _only_unnamed(product_scale, finish.code) if color.strip() else None
            if variant is None and unnamed is not None:
                # The one finished model without a colour is this one: it gets its name.
                product.change_variant(unnamed.id, color=color, colored=finish.colored, now=now)
                variant = unnamed
            new_variant = variant is None
            if variant is None:
                draft = VariantDraft(
                    finish=finish,
                    price_cents=price_cents,
                    color=color,
                    allow_backorder=allow_backorder,
                )
                gtin = internal_gtin(await uow.products.next_gtin_serial())
                variant = product.add_variant(product_scale.id, draft, gtin=gtin, now=now)
            elif variant.price_cents != price_cents:
                product.change_variant(variant.id, price_cents=price_cents, now=now)
            if asset_id is not None:
                await _attach(uow, product, asset_id, alt_text=product.name, now=now)
                product.tag_image(
                    asset_id,
                    scale_code=scale.code,
                    finish_code=finish.code,
                    color=variant.color,
                    now=now,
                )
            if not new_product:
                uow.products.mark_changed(product)
                notice = product.change_notice(now)
                uow.publish(*([] if notice is None else [notice]))
            await _commit(uow)
            return QuickEntry(
                details=await _details(uow, product),
                variant=variant,
                new_product=new_product,
                new_variant=new_variant,
            )

    async def publish_ready(self) -> list[Product]:
        """Put every draft into the shop that meets the rules: the end of a day of quick entries.

        Drafts that still lack something (category, active variant, a ready photo) stay.
        """
        ready: list[Product] = []
        cursor: str | None = None
        while True:
            page = await self.list_products(
                status=ProductStatus.DRAFT, cursor=cursor, limit=ADMIN_PAGE_MAX
            )
            for card in page.items:
                try:
                    details = await self.publish(card.product.id, expected_version=None)
                except ProductNotPublishableError:
                    continue
                ready.append(details.product)
            if page.next_cursor is None:
                return ready
            cursor = page.next_cursor

    async def change_product(
        self,
        product_id: UUID,
        *,
        drafts_only: bool = False,
        expected_version: int | None,
        name: Maybe[str] = UNSET,
        slug: Maybe[str] = UNSET,
        summary: Maybe[str] = UNSET,
        description: Maybe[str] = UNSET,
        prototype: Maybe[str] = UNSET,
        label: Maybe[ProductLabel] = UNSET,
        primary_category_id: Maybe[UUID | None] = UNSET,
        epoch_codes: Maybe[list[str]] = UNSET,
    ) -> ProductDetails:
        async def change(
            uow: CatalogUnitOfWork, product: Product, now: datetime
        ) -> list[DomainEvent]:
            if (
                primary_category_id is not UNSET
                and primary_category_id is not None
                and await uow.categories.get(primary_category_id) is None
            ):
                raise UnknownReferenceError("primary_category_id", str(primary_category_id))
            if epoch_codes is not UNSET:
                (await _references(uow)).check_epochs(epoch_codes)
            if (
                slug is not UNSET
                and slug != product.slug
                and await uow.products.slug_taken(check_slug(slug), except_id=product.id)
            ):
                raise SlugTakenError
            product.change_details(
                name=name,
                slug=slug,
                summary=summary,
                description=description,
                prototype=prototype,
                label=label,
                primary_category_id=primary_category_id,
                epoch_codes=epoch_codes,
                now=now,
            )
            return []

        return await self._change(
            _by_id(product_id), expected_version, change, drafts_only=drafts_only
        )

    async def add_scale(
        self,
        product_id: UUID,
        *,
        drafts_only: bool = False,
        expected_version: int | None,
        scale_code: str,
        dimensions: Dimensions,
    ) -> ProductDetails:
        async def change(
            uow: CatalogUnitOfWork, product: Product, now: datetime
        ) -> list[DomainEvent]:
            scale = (await _references(uow)).scale(scale_code)
            product.add_scale(scale, dimensions, now)
            return []

        return await self._change(
            _by_id(product_id), expected_version, change, drafts_only=drafts_only
        )

    async def change_scale(
        self,
        product_scale_id: UUID,
        *,
        drafts_only: bool = False,
        expected_version: int | None,
        dimensions: Dimensions,
    ) -> ProductDetails:
        async def change(
            uow: CatalogUnitOfWork, product: Product, now: datetime
        ) -> list[DomainEvent]:
            product.change_dimensions(product_scale_id, dimensions, now)
            return []

        return await self._change(
            _by_scale(product_scale_id), expected_version, change, drafts_only=drafts_only
        )

    async def remove_scale(
        self, product_scale_id: UUID, *, drafts_only: bool = False, expected_version: int | None
    ) -> ProductDetails:
        async def change(
            uow: CatalogUnitOfWork, product: Product, now: datetime
        ) -> list[DomainEvent]:
            product.remove_scale(product_scale_id, now)
            return []

        return await self._change(
            _by_scale(product_scale_id), expected_version, change, drafts_only=drafts_only
        )

    async def add_variant(
        self,
        product_scale_id: UUID,
        *,
        drafts_only: bool = False,
        expected_version: int | None,
        finish_code: str,
        price_cents: int,
        color: str = "",
        compare_at_price_cents: int | None = None,
        allow_backorder: bool = True,
        lead_time_weeks: tuple[int, int] | None = None,
        preorder: bool | None = None,
        available_from: date | None = None,
        active: bool = True,
    ) -> ProductDetails:
        async def change(
            uow: CatalogUnitOfWork, product: Product, now: datetime
        ) -> list[DomainEvent]:
            draft = VariantDraft(
                finish=(await _references(uow)).finish(finish_code),
                price_cents=price_cents,
                color=color,
                compare_at_price_cents=compare_at_price_cents,
                allow_backorder=allow_backorder,
                lead_time_weeks=lead_time_weeks,
                preorder=preorder,
                available_from=available_from,
                active=active,
            )
            # Drawn before the checks: a refused variant leaves a gap, which is harmless.
            gtin = internal_gtin(await uow.products.next_gtin_serial())
            product.add_variant(product_scale_id, draft, gtin=gtin, now=now)
            return []

        return await self._change(
            _by_scale(product_scale_id), expected_version, change, drafts_only=drafts_only
        )

    async def change_variant(
        self,
        variant_id: UUID,
        *,
        drafts_only: bool = False,
        expected_version: int | None,
        price_cents: Maybe[int] = UNSET,
        compare_at_price_cents: Maybe[int | None] = UNSET,
        allow_backorder: Maybe[bool] = UNSET,
        lead_time_weeks: Maybe[tuple[int, int] | None] = UNSET,
        preorder: Maybe[bool] = UNSET,
        available_from: Maybe[date | None] = UNSET,
        active: Maybe[bool] = UNSET,
        color: Maybe[str] = UNSET,
    ) -> ProductDetails:
        async def change(
            uow: CatalogUnitOfWork, product: Product, now: datetime
        ) -> list[DomainEvent]:
            _, variant = product.scale_with_variant(variant_id)
            finish = (await _references(uow)).finish(variant.finish_code)
            product.change_variant(
                variant_id,
                price_cents=price_cents,
                compare_at_price_cents=compare_at_price_cents,
                allow_backorder=allow_backorder,
                lead_time_weeks=lead_time_weeks,
                preorder=preorder,
                available_from=available_from,
                active=active,
                color=color,
                colored=finish.colored,
                now=now,
            )
            return []

        return await self._change(
            _by_variant(variant_id), expected_version, change, drafts_only=drafts_only
        )

    async def remove_variant(
        self, variant_id: UUID, *, drafts_only: bool = False, expected_version: int | None
    ) -> ProductDetails:
        async def change(
            uow: CatalogUnitOfWork, product: Product, now: datetime
        ) -> list[DomainEvent]:
            product.remove_variant(variant_id, now)
            return []

        return await self._change(
            _by_variant(variant_id), expected_version, change, drafts_only=drafts_only
        )

    async def attach_image(
        self,
        product_id: UUID,
        *,
        drafts_only: bool = False,
        asset_id: UUID,
        alt_text: str = "",
        color: str = "",
    ) -> ProductDetails:
        """Append an uploaded image to the gallery.

        With ``color``, the image shows the variant of that colour (when the product has
        one), so the shop shows it when a customer picks the colour.

        Needs no version: appending commutes, and the row lock orders concurrent
        uploads of the same gallery.
        """

        async def change(
            uow: CatalogUnitOfWork, product: Product, now: datetime
        ) -> list[DomainEvent]:
            await _attach(uow, product, asset_id, alt_text=alt_text, now=now)
            if color.strip():
                product.tag_image_by_color(asset_id, color, now)
            return []

        return await self._change(_by_id(product_id), None, change, drafts_only=drafts_only)

    async def tag_colors_from_alt_texts(self) -> list[tuple[str, str]]:
        """Tag gallery images without a colour whose alt text ends in one of the product's.

        The photo script wrote the colour only into the alt text ("Stellwerk Altenau, Rot")
        before it tagged images; the shop then showed the first photo for every colour.
        Returns (product, colour) per tagged image. Running it twice changes nothing more.
        """
        async with self._uow() as uow:
            products = await uow.products.search(
                ProductQuery(order=ProductOrder.CREATED, limit=_ALL_PRODUCTS)
            )
        tagged: list[tuple[str, str]] = []
        for found in products:
            hits = {
                media.asset_id: media.alt_text.rsplit(",", 1)[1].strip()
                for media in found.media
                if media.color is None and "," in media.alt_text
            }
            if not any(found.colored_variant(color) for color in hits.values()):
                continue

            async def change(
                uow: CatalogUnitOfWork,
                product: Product,
                now: datetime,
                hits: dict[UUID, str] = hits,
            ) -> list[DomainEvent]:
                for asset_id, color in hits.items():
                    if product.tag_image_by_color(asset_id, color, now):
                        tagged.append((product.name, color))
                return []

            await self._change(_by_id(found.id), None, change)
        return tagged

    async def arrange_gallery(
        self,
        product_id: UUID,
        *,
        drafts_only: bool = False,
        expected_version: int | None,
        entries: list[GalleryEntry],
    ) -> ProductDetails:
        async def change(
            uow: CatalogUnitOfWork, product: Product, now: datetime
        ) -> list[DomainEvent]:
            references = await _references(uow)
            for index, entry in enumerate(entries):
                if entry.finish_code is not None:
                    references.finish(entry.finish_code, field=f"entries.{index}.finish_code")
            main_ready = False
            if entries:
                main = (await uow.images.load([entries[0].asset_id])).get(entries[0].asset_id)
                main_ready = main is not None and main.is_ready
            product.arrange_gallery(entries, main_image_ready=main_ready, now=now)
            return []

        return await self._change(
            _by_id(product_id), expected_version, change, drafts_only=drafts_only
        )

    async def publish(self, product_id: UUID, *, expected_version: int | None) -> ProductDetails:
        async def change(
            uow: CatalogUnitOfWork, product: Product, now: datetime
        ) -> list[DomainEvent]:
            return [
                product.publish(main_image_ready=await _main_image_ready(uow, product), now=now)
            ]

        return await self._change(_by_id(product_id), expected_version, change)

    async def archive(self, product_id: UUID, *, expected_version: int | None) -> ProductDetails:
        async def change(
            uow: CatalogUnitOfWork, product: Product, now: datetime
        ) -> list[DomainEvent]:
            return [product.archive(now)]

        return await self._change(_by_id(product_id), expected_version, change)

    async def delete_product(self, product_id: UUID, *, expected_version: int | None) -> None:
        """Delete a draft or archived product, e.g. a test model.

        Not while orders still to pay or to ship contain it (eBay orders on their way in
        too), pieces of it are reserved or picked or were shipped or assembled, or eBay still
        shows a listing of it. Its pieces that never left the shop go along (with their
        journal), and so do its other eBay listings; orders keep their own name and price.
        """
        async with self._uow() as uow:
            product = await uow.products.get(product_id, for_update=True)
            if product is None:
                raise ProductNotFoundError
            _check_version(product, expected_version)
            product.ensure_deletable()
            variant_ids = product.variant_ids
            if numbers := await uow.neighbours.open_orders(variant_ids):
                raise ProductInOpenOrdersError(numbers)
            pieces = await uow.neighbours.pieces(variant_ids)
            if pieces.kept:
                raise ProductHasHistoryError(pieces.kept)
            if await uow.neighbours.live_listings(product.id):
                raise ProductOnMarketplaceError
            removed = await uow.neighbours.remove_unsold_pieces(variant_ids)
            await uow.neighbours.remove_listings(product.id)
            await uow.products.delete(product)
            await _commit(uow)
        _logger.info(
            "catalog.product.deleted", product=product.name, number=product.number, pieces=removed
        )

    async def _change(
        self,
        load: Callable[[CatalogUnitOfWork], Awaitable[Product]],
        expected_version: int | None,
        change: ProductChange,
        *,
        drafts_only: bool = False,
    ) -> ProductDetails:
        """``drafts_only``: partners change drafts, never what the shop shows (ADR 0055)."""
        now = self._clock.now()
        async with self._uow() as uow:
            product = await load(uow)
            if drafts_only and product.status is not ProductStatus.DRAFT:
                raise ProductNotDraftError
            _check_version(product, expected_version)
            events = await change(uow, product, now)
            uow.products.mark_changed(product)
            notice = None if events else product.change_notice(now)
            uow.publish(*events, *([] if notice is None else [notice]))
            await _commit(uow)
            return await _details(uow, product)

    # --- The shop -----------------------------------------------------------------------

    async def store_products(
        self,
        *,
        category_slug: str | None = None,
        exclude_category_slug: str | None = None,
        scale_code: str | None = None,
        epoch_code: str | None = None,
        finish_code: str | None = None,
        label: ProductLabel | None = None,
        text: str | None = None,
        order: ProductOrder = ProductOrder.PUBLISHED,
        cursor: str | None = None,
        limit: int = 24,
    ) -> ProductPage:
        """Products in the shop, newest first unless ``order`` says otherwise.

        A category includes its subcategories; a scale or an epoch narrows the list to
        products offered in it. ``exclude_category_slug`` leaves out a whole branch (the
        decals, from the models); an unknown slug leaves out nothing.
        """
        if order is ProductOrder.CREATED:
            msg = "the shop lists by publication, price or name"
            raise ValueError(msg)
        async with self._uow() as uow:
            category_ids: frozenset[UUID] | None = None
            if category_slug is not None:
                everything = await uow.categories.all()
                root = next((c for c in everything if c.slug == category_slug), None)
                if root is None:
                    raise CategoryNotFoundError
                category_ids = _subtree(everything, root.id)
            excluded_ids: frozenset[UUID] | None = None
            if exclude_category_slug is not None:
                everything = await uow.categories.all()
                left_out = next((c for c in everything if c.slug == exclude_category_slug), None)
                if left_out is not None:
                    excluded_ids = _subtree(everything, left_out.id)
            references = await _references(uow)
            if scale_code is not None:
                references.scale(scale_code, field="scale")
            if epoch_code is not None:
                references.check_epochs([epoch_code], field="epoch")
            if finish_code is not None and finish_code not in {f.code for f in references.finishes}:
                raise UnknownReferenceError("finish", finish_code)
            query = ProductQuery(
                order=order,
                limit=min(limit, STORE_PAGE_MAX),
                statuses=frozenset({ProductStatus.ACTIVE}),
                category_ids=category_ids,
                excluded_category_ids=excluded_ids,
                scale_code=scale_code,
                epoch_code=epoch_code,
                finish_code=finish_code,
                label=None if label is None else str(label),
                text=text or None,
                after=None if cursor is None else decode_cursor(cursor),
            )
            return await _page(uow, query)

    async def store_product(self, slug: str) -> StoreProduct:
        async with self._uow() as uow:
            product = await uow.products.get_by_slug(slug)
            if product is None or not product.is_active:
                raise ProductNotFoundError
            contents = await uow.kits.contents([scale.id for scale in product.scales])
            kits = {
                scale.scale_code: contents[scale.id]
                for scale in product.scales
                if scale.id in contents
            }
            photos = {line.photo_asset_id for lines in kits.values() for line in lines}
            images = await uow.images.load(
                [entry.asset_id for entry in product.media] + [p for p in photos if p is not None]
            )
            everything = {c.id: c for c in await uow.categories.all()}
            return StoreProduct(
                product=product,
                images={asset_id: image for asset_id, image in images.items() if image.is_ready},
                category_path=_path(everything, product.primary_category_id),
                references=await _references(uow),
                kits=kits,
            )


# --- Helpers ----------------------------------------------------------------------------


def _by_id(product_id: UUID) -> Callable[[CatalogUnitOfWork], Awaitable[Product]]:
    async def load(uow: CatalogUnitOfWork) -> Product:
        product = await uow.products.get(product_id, for_update=True)
        if product is None:
            raise ProductNotFoundError
        return product

    return load


def _by_scale(product_scale_id: UUID) -> Callable[[CatalogUnitOfWork], Awaitable[Product]]:
    async def load(uow: CatalogUnitOfWork) -> Product:
        product = await uow.products.get_for_scale(product_scale_id, for_update=True)
        if product is None:
            raise ProductScaleNotFoundError
        return product

    return load


def _by_variant(variant_id: UUID) -> Callable[[CatalogUnitOfWork], Awaitable[Product]]:
    async def load(uow: CatalogUnitOfWork) -> Product:
        product = await uow.products.get_for_variant(variant_id, for_update=True)
        if product is None:
            raise VariantNotFoundError
        return product

    return load


def _check_version(product: Product, expected_version: int | None) -> None:
    if expected_version is not None and expected_version != product.version:
        raise VersionMismatchError


async def _commit(uow: CatalogUnitOfWork) -> None:
    try:
        await uow.commit()
    except ConcurrentUpdateError as exc:
        raise VersionMismatchError from exc
    except ForeignKeyViolationError as exc:
        # The inventory refers to variants it has units of; removing them would lose history.
        if exc.constraint == _UNITS_OF_VARIANT:
            raise VariantHasUnitsError from exc
        # Manufacturing refers to a product in a scale it has a bill of materials for.
        if exc.constraint == _BOM_OF_PRODUCT_SCALE:
            raise ProductScaleHasBomError from exc
        raise
    except UniqueViolationError as exc:
        rule = _UNIQUE_RULES.get(exc.constraint or "")
        if rule is None:
            raise
        raise rule from exc


async def _new_product(
    uow: CatalogUnitOfWork, *, name: str, slug: str | None, now: datetime
) -> Product:
    number = await uow.products.next_number()
    if slug is not None:
        address = check_slug(slug)
        if await uow.products.slug_taken(address):
            raise SlugTakenError
    else:
        address = slugify(name)
        if await uow.products.slug_taken(address):
            # The number makes a generated address unique.
            address = check_slug(f"{address[:70]}-{number}")
            if await uow.products.slug_taken(address):
                raise SlugTakenError
    product = Product.create(number=number, name=name, slug=address, now=now)
    uow.products.add(product)
    return product


def _only_unnamed(product_scale: ProductScale, finish_code: str) -> Variant | None:
    """The variant of this finish if it is the only one and has no colour yet."""
    variants = [v for v in product_scale.variants if v.finish_code == finish_code]
    return variants[0] if len(variants) == 1 and not variants[0].color else None


async def _attach(
    uow: CatalogUnitOfWork, product: Product, asset_id: UUID, *, alt_text: str, now: datetime
) -> None:
    image = (await uow.images.load([asset_id])).get(asset_id)
    if image is None:
        raise UnknownReferenceError("asset_id", str(asset_id))
    if image.status not in _ATTACHABLE:
        raise InvalidFieldError("asset_id", "not_uploaded", "the upload is not complete")
    product.attach_image(asset_id, alt_text=alt_text, now=now)


async def _references(uow: CatalogUnitOfWork) -> References:
    return References(
        scales=await uow.references.scales(),
        finishes=await uow.references.finishes(),
        epochs=await uow.references.epochs(),
    )


async def _main_image_ready(uow: CatalogUnitOfWork, product: Product) -> bool:
    main = product.main_image
    if main is None:
        return False
    image = (await uow.images.load([main.asset_id])).get(main.asset_id)
    return image is not None and image.is_ready


async def _details(uow: CatalogUnitOfWork, product: Product) -> ProductDetails:
    images = await uow.images.load([entry.asset_id for entry in product.media])
    main = product.main_image
    main_ready = main is not None and main.asset_id in images and images[main.asset_id].is_ready
    return ProductDetails(
        product=product,
        images=images,
        blockers=product.publish_blockers(main_image_ready=main_ready),
    )


async def _page(uow: CatalogUnitOfWork, query: ProductQuery) -> ProductPage:
    # One more than asked for tells whether another page follows.
    found = await uow.products.search(replace(query, limit=query.limit + 1))
    page, more = found[: query.limit], len(found) > query.limit
    mains = {p.id: p.main_image for p in page}
    images = await uow.images.load([m.asset_id for m in mains.values() if m is not None])
    items = []
    for product in page:
        main = mains[product.id]
        items.append(
            ProductCard(
                product=product, main_image=None if main is None else images.get(main.asset_id)
            )
        )
    next_cursor = None
    if more and page:
        last = page[-1]
        next_cursor = encode_cursor(_cursor_after(last, query.order))
    return ProductPage(items=items, next_cursor=next_cursor)


def _cursor_after(product: Product, order: ProductOrder) -> ProductCursor:
    match order:
        case ProductOrder.PUBLISHED:
            return ProductCursor(id=product.id, published_at=product.published_at)
        case ProductOrder.PRICE_ASC | ProductOrder.PRICE_DESC:
            return ProductCursor(id=product.id, price_cents=product.lowest_price_cents)
        case ProductOrder.NAME:
            return ProductCursor(id=product.id, name=product.name)
        case ProductOrder.CREATED:
            return ProductCursor(id=product.id)


def _check_no_cycle(categories: list[Category], category_id: UUID, parent_id: UUID) -> None:
    parents = {c.id: c.parent_id for c in categories}
    if parent_id not in parents:
        raise UnknownReferenceError("parent_id", str(parent_id))
    current: UUID | None = parent_id
    while current is not None:
        if current == category_id:
            raise CategoryCycleError
        current = parents.get(current)


def _subtree(categories: list[Category], root_id: UUID) -> frozenset[UUID]:
    children: dict[UUID | None, list[UUID]] = {}
    for category in categories:
        children.setdefault(category.parent_id, []).append(category.id)
    found: set[UUID] = set()
    pending = [root_id]
    while pending:
        current = pending.pop()
        if current not in found:
            found.add(current)
            pending.extend(children.get(current, []))
    return frozenset(found)


def _path(categories: dict[UUID, Category], category_id: UUID | None) -> list[Category]:
    path: list[Category] = []
    current = category_id
    while current is not None and current in categories and len(path) < len(categories):
        category = categories[current]
        path.append(category)
        current = category.parent_id
    return list(reversed(path))
