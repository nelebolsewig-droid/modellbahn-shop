"""Catalogue of the shop, public: ``/api/v1/store`` (navigation, product list, product page)."""

from typing import Annotated, Final, Literal

from fastapi import APIRouter, Query, Response

from modellbahn.modules.catalog.api.deps import STORE_CACHE_CONTROL, CatalogServiceDep
from modellbahn.modules.catalog.api.schemas import (
    NavigationOut,
    StoreProductOut,
    StoreProductPageOut,
)
from modellbahn.modules.catalog.application.ports import ProductOrder
from modellbahn.modules.catalog.domain.model import ProductLabel
from modellbahn.modules.i18n.contracts.texts import StoreLocalizer
from modellbahn.platform.errors import problems

router = APIRouter(prefix="/store", tags=["store-catalog"])

# The catalogue's German texts, shown in the visitor's language where translated (ADR 0056):
# product texts, category, finish and epoch names, kit parts, photo captions. Colours stay
# German: they are keys (the colour dot, the photo for a colour); the shop translates them.
_TEXTS: Final = frozenset(
    {"name", "summary", "description", "prototype", "alt_text", "period"}
)

StoreSort = Literal["newest", "price_asc", "price_desc", "name"]
_STORE_ORDERS: Final[dict[str, ProductOrder]] = {
    "newest": ProductOrder.PUBLISHED,
    "price_asc": ProductOrder.PRICE_ASC,
    "price_desc": ProductOrder.PRICE_DESC,
    "name": ProductOrder.NAME,
}


@router.get(
    "/navigation",
    operation_id="getStoreNavigation",
    summary="Categories, scales, finishes and epochs for menus and filters, with counts",
    responses=problems(unsafe=False),
)
async def get_navigation(
    response: Response, service: CatalogServiceDep, localize: StoreLocalizer
) -> NavigationOut:
    navigation = await service.navigation()
    response.headers["Cache-Control"] = STORE_CACHE_CONTROL
    return await localize(NavigationOut.from_navigation(navigation), _TEXTS)


@router.get(
    "/products",
    operation_id="listStoreProducts",
    summary="Products in the shop, newest first",
    responses=problems({404: ["category_not_found"]}, unsafe=False),
)
async def list_products(
    response: Response,
    service: CatalogServiceDep,
    localize: StoreLocalizer,
    *,
    category: Annotated[
        str | None,
        Query(max_length=80, description="Category slug; includes its subcategories."),
    ] = None,
    exclude_category: Annotated[
        str | None,
        Query(max_length=80, description="Category slug left out with its subcategories."),
    ] = None,
    scale: Annotated[
        str | None, Query(max_length=10, description="Scale code, e.g. H0 or 124 (1:24).")
    ] = None,
    epoch: Annotated[str | None, Query(max_length=10, description="Epoch code, e.g. III.")] = None,
    finish: Annotated[
        str | None,
        Query(max_length=20, description="Finish code: unpainted (kit) or painted (finished)."),
    ] = None,
    label: Annotated[ProductLabel | None, Query(description="adp or a partner label.")] = None,
    q: Annotated[str | None, Query(max_length=200, description="German full-text search.")] = None,
    sort: Annotated[
        StoreSort, Query(description="Newest first (default), by price or by name.")
    ] = "newest",
    cursor: Annotated[str | None, Query(max_length=500)] = None,
    limit: Annotated[int, Query(ge=1, le=48)] = 24,
) -> StoreProductPageOut:
    page = await service.store_products(
        category_slug=category,
        exclude_category_slug=exclude_category,
        scale_code=scale,
        epoch_code=epoch,
        finish_code=finish,
        label=label,
        text=q,
        order=_STORE_ORDERS[sort],
        cursor=cursor,
        limit=limit,
    )
    references = await service.references()
    response.headers["Cache-Control"] = STORE_CACHE_CONTROL
    out = StoreProductPageOut.from_page(
        page,
        scale_order=[s.code for s in references.scales],
        finish_order=[f.code for f in references.finishes],
        scale_code=scale,
        finish_code=finish,
        decal_category_ids=await service.decal_category_ids(),
    )
    return await localize(out, _TEXTS)


@router.get(
    "/products/{slug}",
    operation_id="getStoreProduct",
    summary="A product page: scales, finishes, prices, gallery",
    responses=problems({404: ["product_not_found"]}, unsafe=False),
)
async def get_product(
    slug: str, response: Response, service: CatalogServiceDep, localize: StoreLocalizer
) -> StoreProductOut:
    found = await service.store_product(slug)
    response.headers["Cache-Control"] = STORE_CACHE_CONTROL
    return await localize(StoreProductOut.from_store_product(found), _TEXTS)
