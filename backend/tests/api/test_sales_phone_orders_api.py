"""Orders taken on the phone or from WhatsApp over HTTP (ADR 0060)."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any, Final
from uuid import UUID, uuid4

import pytest
from asgi_lifespan import LifespanManager
from fastapi import FastAPI
from httpx import AsyncClient

from modellbahn.main import create_app
from modellbahn.modules.catalog.application.services import CatalogService, ProductDetails
from modellbahn.modules.media.application.services import MediaService
from modellbahn.platform.config import Settings
from modellbahn.platform.mail import InMemoryMailer
from tests.api.helpers import assert_problem
from tests.api.test_sales_api import ADDRESS, ADMIN_ORDERS
from tests.conftest import Deliver
from tests.media_support import InMemoryMediaStorage
from tests.sales_support import shop_product, variant_id
from tests.support import mails_to

PHONE_ORDERS: Final = "/api/v1/admin/phone-orders"
CUSTOMER: Final = "anruf@example.de"


@pytest.fixture
async def app(settings: Settings, media: MediaService) -> AsyncIterator[FastAPI]:
    with_account = settings.model_copy(
        update={
            "bank_account_holder": "Modellbahn-Shop",
            "bank_iban": "DE02120300000000202051",
            "bank_bic": "BYLADEM1001",
            "bank_name": "Testbank",
        }
    )
    app = create_app(with_account)
    app.state.media_service = media
    async with LifespanManager(app):
        yield app


@pytest.fixture
async def painted(
    catalog: CatalogService,
    media: MediaService,
    media_storage: InMemoryMediaStorage,
    deliver: Deliver,
) -> UUID:
    product: ProductDetails = await shop_product(catalog, media, media_storage, deliver)
    return variant_id(product, "H0", "painted")


async def take(client: AsyncClient, painted: UUID, *, via: str, payment: str) -> dict[str, Any]:
    lines = [{"variant_id": str(painted), "quantity": 1}]
    quote = await client.post(f"{PHONE_ORDERS}/quote", json={"lines": lines, "country_code": "DE"})
    assert quote.status_code == 200, quote.text
    response = await client.post(
        PHONE_ORDERS,
        json={
            "via": via,
            "lines": lines,
            "email": CUSTOMER,
            "phone": " 0171 2345678 ",
            "address": ADDRESS,
            "payment": payment,
            "expected_total_cents": quote.json()["totals"]["total_cents"],
        },
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


class TestPhoneOrders:
    async def test_only_the_office_takes_orders(
        self, client: AsyncClient, packer_client: AsyncClient
    ) -> None:
        assert_problem(await client.get(PHONE_ORDERS), 401, "not_authenticated")
        assert (await packer_client.get(PHONE_ORDERS)).status_code == 403

    async def test_options(self, staff_client: AsyncClient) -> None:
        response = await staff_client.get(PHONE_ORDERS)
        assert response.status_code == 200, response.text
        assert response.json()["bank_transfer"] is True

    async def test_taken_on_the_phone_paid_in_advance(
        self,
        staff_client: AsyncClient,
        painted: UUID,
        deliver: Deliver,
        mailer: InMemoryMailer,
    ) -> None:
        placed = await take(staff_client, painted, via="phone", payment="bank_transfer")
        details = (await staff_client.get(f"{ADMIN_ORDERS}/{placed['id']}")).json()
        assert details["number"] == placed["number"]
        assert details["taken_via"] == "phone"
        assert details["taken_at_fair"] is False
        assert details["contact_phone"] == "0171 2345678"
        assert [p["provider"] for p in details["payments"]] == ["bank_transfer"]
        (listed,) = (await staff_client.get(ADMIN_ORDERS)).json()["items"]
        assert listed["taken_via"] == "phone"
        await deliver()
        received = mails_to(mailer, CUSTOMER)
        assert any("Bestellung am Telefon bei" in mail.text for mail in received)

        booked = await staff_client.post(f"{ADMIN_ORDERS}/{placed['id']}/bank-transfer")
        assert booked.status_code == 200, booked.text
        today = datetime.now(UTC).date()
        report = await staff_client.get(
            "/api/v1/admin/sales/report",
            params={
                "start": (today - timedelta(days=1)).isoformat(),
                "end": (today + timedelta(days=1)).isoformat(),
            },
        )
        assert report.status_code == 200, report.text
        assert {line["channel"] for line in report.json()["lines"]} == {"phone"}

    async def test_taken_from_whatsapp(self, staff_client: AsyncClient, painted: UUID) -> None:
        placed = await take(staff_client, painted, via="whatsapp", payment="bank_transfer")
        details = (await staff_client.get(f"{ADMIN_ORDERS}/{placed['id']}")).json()
        assert details["taken_via"] == "whatsapp"

    async def test_an_unknown_way_is_refused(
        self, staff_client: AsyncClient, painted: UUID
    ) -> None:
        response = await staff_client.post(
            PHONE_ORDERS,
            json={
                "via": "fax",
                "lines": [{"variant_id": str(painted), "quantity": 1}],
                "email": CUSTOMER,
                "address": ADDRESS,
                "payment": "bank_transfer",
                "expected_total_cents": 1,
            },
            headers={"Idempotency-Key": str(uuid4())},
        )
        assert_problem(response, 422, "validation_failed")
