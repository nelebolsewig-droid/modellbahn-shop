"""Read-only facade for the variants the shop sells, for the sales module.

It runs SQL, so a domain layer must not import it (the pure-domain contract says so).
"""

from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Final
from uuid import UUID

from sqlalchemy import ColumnElement, case, func, select

from modellbahn.modules.catalog.domain.model import ProductStatus, preorder_lead_time
from modellbahn.modules.catalog.infrastructure.tables import (
    categories,
    finishes,
    product_media,
    product_scales,
    production_settings,
    products,
    scales,
    variants,
)
from modellbahn.platform.uow import UnitOfWork

__all__ = [
    "VARIANT_REFERENCE",
    "SaleVariant",
    "load_product_variants",
    "load_sale_variants",
    "load_shop_lead_time",
    "load_variant_by_gtin",
    "load_variants_of_product",
]

VARIANT_REFERENCE: Final = "catalog.variants.id"
"""Target for another module's foreign key to a variant (``RESTRICT``: a variant with
stock cannot be deleted). Importing it also puts the catalogue tables on the shared
metadata, which SQLAlchemy needs to resolve the key."""


_DECALS_SLUG: Final = "decals"


@dataclass(frozen=True, slots=True)
class SaleVariant:
    """What a cart and an order need to know about a variant, as it is right now."""

    variant_id: UUID
    gtin: str
    product_id: UUID
    product_scale_id: UUID
    """The product in the variant's scale: its bill of materials says what a piece is made of."""
    product_slug: str
    product_name: str
    scale_code: str
    scale_name: str
    finish_code: str
    finish_name: str
    color: str
    """Empty for a kit and for a finished model in one colour only."""
    sku: str
    price_cents: int
    compare_at_price_cents: int | None
    image_asset_id: UUID | None
    """The gallery image that fits scale, finish and colour best (else an untagged one)."""
    purchasable: bool
    """In the shop and active: only such variants go into a cart and into an order."""
    allow_backorder: bool
    """Made again: may be sold beyond the stock, the workshop makes the rest (ADR 0029)."""
    lead_time_weeks: tuple[int, int] | None
    """How many weeks making one takes (from, to): its own lead time or the shop's; set
    for every variant made again."""
    own_lead_time: bool = False
    """The lead time is the variant's own, not the shop's (eBay offers only such variants
    beyond the stock, as before ADR 0029)."""
    preorder: bool = False
    """Sold as a pre-order beyond the stock: "Vorbestellen" (ADR 0041)."""
    available_from: date | None = None
    """When a pre-order is expected to ship; ``lead_time_weeks`` then counts the weeks
    until that day."""
    decal: bool = False
    """In the decals' branch: no kit and no finished model, so its finish is never named."""

    @property
    def shown_finish_name(self) -> str:
        """The finish as the shop names it: empty for a decal."""
        return "" if self.decal else self.finish_name

    @property
    def variant_name(self) -> str:
        """``H0 · Fertigmodell, Gelb``: the variant without the product name; ``H0`` for a decal."""
        finish = ", ".join(part for part in (self.shown_finish_name, self.color) if part)
        return f"{self.scale_name} · {finish}" if finish else self.scale_name

    @property
    def title(self) -> str:
        """``IFA ADK 70 Autokran · H0 · Fertigmodell, Gelb``, as an order line freezes it."""
        return f"{self.product_name} · {self.variant_name}"


async def load_sale_variants(
    uow: UnitOfWork, variant_ids: Collection[UUID]
) -> dict[UUID, SaleVariant]:
    """The variants among ``variant_ids``, read inside the caller's unit of work.

    Unknown ids are missing from the result; variants of products that left the shop
    are returned, but not ``purchasable``.
    """
    ids = list(set(variant_ids))
    if not ids:
        return {}
    found = await _load(uow, variants.c.id.in_(ids))
    return {variant.variant_id: variant for variant in found}


async def load_product_variants(uow: UnitOfWork, slug: str) -> list[SaleVariant]:
    """Every variant of the product with ``slug`` (empty if there is no such product)."""
    return await _load(uow, products.c.slug == slug)


async def load_variants_of_product(uow: UnitOfWork, product_id: UUID) -> list[SaleVariant]:
    """Every variant of the product with ``product_id`` (empty if there is no such product)."""
    return await _load(uow, products.c.id == product_id)


async def load_variant_by_gtin(uow: UnitOfWork, gtin: str) -> SaleVariant | None:
    """The variant whose EAN-13 is ``gtin``, if any (a scanned barcode)."""
    found = await _load(uow, variants.c.gtin == gtin)
    return found[0] if found else None


async def _load(uow: UnitOfWork, condition: ColumnElement[bool]) -> list[SaleVariant]:
    rows = (
        await uow.session.execute(
            select(
                variants.c.id,
                variants.c.product_scale_id,
                variants.c.sku,
                variants.c.gtin,
                variants.c.price_cents,
                variants.c.compare_at_price_cents,
                variants.c.active,
                variants.c.allow_backorder,
                variants.c.preorder,
                variants.c.available_from,
                *made_within(),
                (variants.c.lead_time_min_weeks.is_not(None)).label("own_lead_time"),
                variants.c.finish_code,
                variants.c.color,
                finishes.c.name.label("finish_name"),
                product_scales.c.scale_code,
                scales.c.name.label("scale_name"),
                products.c.id.label("product_id"),
                products.c.slug,
                products.c.name,
                products.c.status,
                products.c.primary_category_id,
            )
            .join(finishes, finishes.c.code == variants.c.finish_code)
            .join(product_scales, product_scales.c.id == variants.c.product_scale_id)
            .join(scales, scales.c.code == product_scales.c.scale_code)
            .join(products, products.c.id == product_scales.c.product_id)
            .where(condition)
            .order_by(scales.c.ratio_denominator.desc(), finishes.c.position, variants.c.color)
        )
    ).all()
    if not rows:
        return []
    galleries: defaultdict[UUID, list[_Photo]] = defaultdict(list)
    media_rows = await uow.session.execute(
        select(
            product_media.c.product_id,
            product_media.c.position,
            product_media.c.asset_id,
            product_media.c.scale_code,
            product_media.c.finish_code,
            product_media.c.color,
        ).where(product_media.c.product_id.in_({row.product_id for row in rows}))
    )
    for media in media_rows:
        galleries[media.product_id].append(
            _Photo(media.position, media.asset_id, media.scale_code, media.finish_code, media.color)
        )
    decal_ids = await _decal_category_ids(uow)
    today = datetime.now(UTC).date()
    return [
        SaleVariant(
            variant_id=row.id,
            gtin=row.gtin,
            product_id=row.product_id,
            product_scale_id=row.product_scale_id,
            product_slug=row.slug,
            product_name=row.name,
            scale_code=row.scale_code,
            scale_name=row.scale_name,
            finish_code=row.finish_code,
            finish_name=row.finish_name,
            color=row.color,
            sku=row.sku,
            price_cents=row.price_cents,
            compare_at_price_cents=row.compare_at_price_cents,
            image_asset_id=_best_image(
                galleries[row.product_id], row.scale_code, row.finish_code, row.color
            ),
            purchasable=row.active and row.status == ProductStatus.ACTIVE,
            allow_backorder=row.allow_backorder,
            lead_time_weeks=preorder_lead_time(
                (
                    (row.made_within_min_weeks, row.made_within_max_weeks)
                    if row.made_within_min_weeks is not None
                    else None
                ),
                row.available_from,
                today,
            ),
            own_lead_time=row.own_lead_time,
            preorder=row.preorder,
            available_from=row.available_from,
            decal=row.primary_category_id in decal_ids,
        )
        for row in rows
    ]


async def _decal_category_ids(uow: UnitOfWork) -> frozenset[UUID]:
    """The decals' root category and everything below it."""
    rows = (
        await uow.session.execute(
            select(categories.c.id, categories.c.parent_id, categories.c.slug)
        )
    ).all()
    children: defaultdict[UUID | None, list[UUID]] = defaultdict(list)
    for row in rows:
        children[row.parent_id].append(row.id)
    pending = [row.id for row in rows if row.slug == _DECALS_SLUG]
    found: set[UUID] = set()
    while pending:
        current = pending.pop()
        if current not in found:
            found.add(current)
            pending.extend(children[current])
    return frozenset(found)


async def load_shop_lead_time(uow: UnitOfWork) -> tuple[int, int]:
    """The shop's lead time as it is now, in weeks from and to (ADR 0029)."""
    row = (
        await uow.session.execute(
            select(
                production_settings.c.default_lead_time_min_weeks,
                production_settings.c.default_lead_time_max_weeks,
            ).where(production_settings.c.id == 1)
        )
    ).one()
    return int(row[0]), int(row[1])


def made_within() -> tuple[ColumnElement[int | None], ColumnElement[int | None]]:
    """How many weeks making a piece of the variant takes, from and to (labelled
    ``made_within_min_weeks``, ``made_within_max_weeks``): its own lead time or the shop's
    as it is now; ``NULL`` for a variant not made again (ADR 0029)."""
    return (
        _made_within(
            variants.c.lead_time_min_weeks, production_settings.c.default_lead_time_min_weeks
        ).label("made_within_min_weeks"),
        _made_within(
            variants.c.lead_time_max_weeks, production_settings.c.default_lead_time_max_weeks
        ).label("made_within_max_weeks"),
    )


def _made_within(own: ColumnElement[int], shop: ColumnElement[int]) -> ColumnElement[int | None]:
    shop_now = select(shop).where(production_settings.c.id == 1).scalar_subquery()
    return case((variants.c.allow_backorder, func.coalesce(own, shop_now)), else_=None)


@dataclass(frozen=True, slots=True)
class _Photo:
    position: int
    asset_id: UUID
    scale_code: str | None
    finish_code: str | None
    color: str | None


def _best_image(
    gallery: list[_Photo], scale_code: str, finish_code: str, color: str
) -> UUID | None:
    # Same order as the product page's stage: a photo of the chosen scale, finish and
    # colour first, then untagged ones, then photos of other variants; ties by position.
    def score(tag: str | None, chosen: str) -> int:
        return (
            0
            if tag is not None and tag.casefold() == chosen.casefold()
            else 1
            if tag is None
            else 2
        )

    if not gallery:
        return None
    best = min(
        gallery,
        key=lambda photo: (
            score(photo.scale_code, scale_code)
            + score(photo.finish_code, finish_code)
            + score(photo.color, color or ""),
            photo.position,
        ),
    )
    return best.asset_id
