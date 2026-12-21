"""The partners' profit share over HTTP (ADR 0063): income from the shop's records,
expenses entered by an owner, shares to the cent; owners only."""

from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient

from modellbahn.modules.catalog.application.services import CatalogService, ProductDetails
from modellbahn.modules.media.application.services import MediaService
from tests.api.helpers import assert_problem
from tests.api.test_sales_api import paid_order
from tests.api.test_sales_report_api import INVENTORY, stock_up
from tests.conftest import Deliver
from tests.media_support import InMemoryMediaStorage
from tests.sales_support import shop_product, variant_id

SHARE = "/api/v1/admin/profit-share"


@pytest.fixture
async def painted(
    catalog: CatalogService,
    media: MediaService,
    media_storage: InMemoryMediaStorage,
    deliver: Deliver,
) -> UUID:
    product: ProductDetails = await shop_product(catalog, media, media_storage, deliver)
    return variant_id(product, "H0", "painted")


def today() -> str:
    return datetime.now(ZoneInfo("Europe/Berlin")).date().isoformat()


async def test_shares_to_the_cent(
    client: AsyncClient, staff_client: AsyncClient, painted: UUID
) -> None:
    order = await paid_order(client, painted)
    (code,) = await stock_up(staff_client, painted, 1)
    await staff_client.post(
        f"{INVENTORY}/units/{code}/scrap",
        json={"reason": "sold", "channel": "fair", "price_cents": 3500},
    )
    added = await staff_client.post(
        f"{SHARE}/expenses",
        json={
            "spent_on": today(),
            "category": "material",
            "description": "Resin 5 kg",
            "gross_cents": 11900,
            "vat_percent": 19,
        },
    )
    assert added.status_code == 201, added.text
    assert added.json()["net_cents"] == 10000

    response = await staff_client.get(SHARE, params={"month": today()})
    assert response.status_code == 200, response.text
    body = response.json()
    gross = order["totals"]["total_cents"] + 3500
    assert body["income_gross_cents"] == gross
    assert body["income_net_cents"] == gross - body["income_vat_cents"]
    assert body["expenses_net_cents"] == 10000
    share = body["share"]
    assert share["profit_cents"] == body["income_net_cents"] - 10000
    base = share["base_cents"]
    assert [(s["name"], s["cents"]) for s in share["shares"]] == [
        ("Nele", (2 * base * 20 + 100) // 200),
        ("Hannes", (2 * base * 20 + 100) // 200),
    ]
    assert share["company_cents"] == base - 2 * share["shares"][0]["cents"]
    assert body["history"][0]["month"] == "2026-11-01"
    assert body["due_on"].endswith("-15")

    removed = await staff_client.delete(f"{SHARE}/expenses/{added.json()['id']}")
    assert removed.status_code == 204
    again = await staff_client.delete(f"{SHARE}/expenses/{added.json()['id']}")
    assert_problem(again, 404, "expense_not_found")


async def test_owners_only(packer_client: AsyncClient) -> None:
    response = await packer_client.get(SHARE, params={"month": today()})
    assert response.status_code == 403


async def test_months_before_the_contract_are_refused(staff_client: AsyncClient) -> None:
    response = await staff_client.get(SHARE, params={"month": "2026-10-15"})
    assert response.status_code == 422
