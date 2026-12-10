"""The fair's iPad over HTTP (ADR 0058): started by staff, ordering only, booked by hand."""

from collections.abc import AsyncIterator
from typing import Any, Final
from uuid import UUID, uuid4

import pytest
from asgi_lifespan import LifespanManager
from fastapi import FastAPI
from httpx import AsyncClient

from modellbahn.main import create_app
from modellbahn.modules.catalog.application.services import CatalogService, ProductDetails
from modellbahn.modules.media.application.services import MediaService
from modellbahn.modules.sales.api.kiosk import KIOSK_COOKIE_NAME
from modellbahn.platform.config import Settings
from modellbahn.platform.mail import InMemoryMailer
from tests.api.helpers import ClientFactory, assert_problem
from tests.api.test_sales_api import ADDRESS, ADMIN_ORDERS
from tests.conftest import SHOP_EMAIL, Deliver
from tests.media_support import InMemoryMediaStorage
from tests.sales_support import shop_product, variant_id
from tests.support import mails_to

KIOSK: Final = "/api/v1/kiosk"
START: Final = "/api/v1/admin/kiosk"
CUSTOMER: Final = "messe@example.de"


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


@pytest.fixture
async def ipad(staff_client: AsyncClient, make_client: ClientFactory) -> AsyncIterator[AsyncClient]:
    """A device that carries only the kiosk cookie, as the iPad does after the start."""
    started = await staff_client.post(START)
    assert started.status_code == 201, started.text
    assert started.json()["bank_transfer"] is True
    token = staff_client.cookies[KIOSK_COOKIE_NAME]
    async with make_client() as client:
        client.cookies.set(KIOSK_COOKIE_NAME, token)
        yield client


async def order(ipad: AsyncClient, painted: UUID, payment: str) -> dict[str, Any]:
    lines = [{"variant_id": str(painted), "quantity": 2}]
    quote = await ipad.post(f"{KIOSK}/quote", json={"lines": lines, "country_code": "DE"})
    assert quote.status_code == 200, quote.text
    response = await ipad.post(
        f"{KIOSK}/orders",
        json={
            "lines": lines,
            "email": CUSTOMER,
            "address": ADDRESS,
            "payment": payment,
            "expected_total_cents": quote.json()["totals"]["total_cents"],
        },
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


class TestFairKiosk:
    async def test_a_device_without_the_kiosk_orders_nothing(
        self, client: AsyncClient, painted: UUID
    ) -> None:
        assert_problem(await client.get(KIOSK), 403, "kiosk_not_active")
        response = await client.post(
            f"{KIOSK}/quote", json={"lines": [{"variant_id": str(painted), "quantity": 1}]}
        )
        assert_problem(response, 403, "kiosk_not_active")

    async def test_the_kiosk_opens_nothing_of_the_stellwerk(self, ipad: AsyncClient) -> None:
        assert (await ipad.get(KIOSK)).status_code == 200
        assert_problem(await ipad.get(ADMIN_ORDERS), 401, "not_authenticated")
        assert_problem(await ipad.post(START), 401, "not_authenticated")

    async def test_paid_at_the_stand(
        self,
        ipad: AsyncClient,
        staff_client: AsyncClient,
        painted: UUID,
        deliver: Deliver,
        mailer: InMemoryMailer,
    ) -> None:
        placed = await order(ipad, painted, "stand")
        assert placed["payment"] == "stand"

        (listed,) = (await staff_client.get(ADMIN_ORDERS)).json()["items"]
        details = (await staff_client.get(f"{ADMIN_ORDERS}/{listed['id']}")).json()
        assert details["number"] == placed["number"]
        assert details["taken_at_fair"] is True
        assert details["status"] == "pending_payment"
        assert details["bank_transfer"] is None
        assert [p["provider"] for p in details["payments"]] == ["stand"]

        await deliver()
        (received,) = mails_to(mailer, CUSTOMER)
        assert "am Stand" in received.text

        booked = await staff_client.post(f"{ADMIN_ORDERS}/{listed['id']}/bank-transfer")
        assert booked.status_code == 200, booked.text
        assert booked.json()["status"] == "paid"

    async def test_paid_by_transfer(
        self, ipad: AsyncClient, staff_client: AsyncClient, painted: UUID
    ) -> None:
        await order(ipad, painted, "bank_transfer")
        (listed,) = (await staff_client.get(ADMIN_ORDERS)).json()["items"]
        details = (await staff_client.get(f"{ADMIN_ORDERS}/{listed['id']}")).json()
        assert details["taken_at_fair"] is True
        assert [p["provider"] for p in details["payments"]] == ["bank_transfer"]

    async def test_ending_locks_the_device(self, ipad: AsyncClient, painted: UUID) -> None:
        assert (await ipad.delete(KIOSK)).status_code == 204
        assert_problem(await ipad.get(KIOSK), 403, "kiosk_not_active")

    async def test_a_wish_reaches_the_stellwerk(
        self,
        ipad: AsyncClient,
        staff_client: AsyncClient,
        deliver: Deliver,
        mailer: InMemoryMailer,
    ) -> None:
        response = await ipad.post(
            f"{KIOSK}/wishes",
            json={
                "text": "  Kraz 255 als Kipper in TT  ",
                "name": "Erika Mustermann",
                "email": CUSTOMER,
            },
        )
        assert response.status_code == 201, response.text
        assert response.json()["text"] == "Kraz 255 als Kipper in TT"
        await deliver()
        (confirmation,) = mails_to(mailer, CUSTOMER)
        assert confirmation.subject == "Dein Sonderwunsch ist bei uns angekommen"
        assert "Hallo Erika Mustermann," in confirmation.text
        assert "am Messestand" in confirmation.text
        assert "Kraz 255 als Kipper in TT" in confirmation.text
        assert mails_to(mailer, SHOP_EMAIL) == []
        assert_problem(await ipad.get(f"{START}/wishes"), 401, "not_authenticated")

        (wish,) = (await staff_client.get(f"{START}/wishes")).json()["items"]
        assert (wish["source"], wish["name"], wish["phone"], wish["done_at"]) == (
            "fair",
            "Erika Mustermann",
            "",
            None,
        )
        done = await staff_client.post(f"{START}/wishes/{wish['id']}/done")
        assert done.status_code == 200, done.text
        assert done.json()["done_at"] is not None
        missing = await staff_client.post(f"{START}/wishes/{uuid4()}/done")
        assert_problem(missing, 404, "wish_not_found")

    async def test_a_wish_needs_a_text(self, ipad: AsyncClient) -> None:
        response = await ipad.post(
            f"{KIOSK}/wishes", json={"text": "   ", "name": "Erika", "email": CUSTOMER}
        )
        assert_problem(response, 422, "validation_failed")


class TestWishesBeyondTheFair:
    async def test_a_wish_from_the_shop_page(
        self,
        client: AsyncClient,
        staff_client: AsyncClient,
        deliver: Deliver,
        mailer: InMemoryMailer,
    ) -> None:
        response = await client.post(
            "/api/v1/wishes",
            json={"text": "Tatra 813 in H0", "name": "Max", "email": CUSTOMER, "phone": "0170 1"},
        )
        assert response.status_code == 201, response.text
        assert response.json() == {"received": True}
        await deliver()
        (confirmation,) = mails_to(mailer, CUSTOMER)
        assert "am Messestand" not in confirmation.text
        assert "schön, dass du dich bei uns meldest!" in confirmation.text
        (note,) = mails_to(mailer, SHOP_EMAIL)
        assert note.subject == "Neuer Sonderwunsch von Max"
        assert "Tatra 813 in H0" in note.text
        assert "0170 1" in note.text
        (wish,) = (await staff_client.get(f"{START}/wishes")).json()["items"]
        assert wish["source"] == "shop"

    async def test_a_bot_in_the_trap_notes_nothing(
        self,
        client: AsyncClient,
        staff_client: AsyncClient,
        deliver: Deliver,
        mailer: InMemoryMailer,
    ) -> None:
        response = await client.post(
            "/api/v1/wishes",
            json={"text": "Spam", "name": "Bot", "email": CUSTOMER, "website": "http://x"},
        )
        assert response.status_code == 201, response.text
        await deliver()
        assert mails_to(mailer, CUSTOMER) == []
        assert (await staff_client.get(f"{START}/wishes")).json()["items"] == []

    async def test_a_wish_on_the_phone(
        self,
        client: AsyncClient,
        staff_client: AsyncClient,
        deliver: Deliver,
        mailer: InMemoryMailer,
    ) -> None:
        payload = {"text": "Ural 4320 in TT", "name": "Erika", "email": CUSTOMER}
        assert_problem(await client.post(f"{START}/wishes", json=payload), 401, "not_authenticated")
        response = await staff_client.post(f"{START}/wishes", json=payload)
        assert response.status_code == 201, response.text
        assert response.json()["source"] == "phone"
        await deliver()
        (confirmation,) = mails_to(mailer, CUSTOMER)
        assert "schön, dass du dich bei uns gemeldet hast!" in confirmation.text
        assert mails_to(mailer, SHOP_EMAIL) == []
