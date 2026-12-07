"""Return labels without a database (ADR 0057): DHL's Returns API against a fake DHL,
the test carrier and which carrier the settings pick."""

import base64
import json

import httpx
import pytest
from pydantic import SecretStr

from modellbahn.modules.sales.application.ports import ReturnRequest
from modellbahn.modules.sales.domain.errors import CarrierRejectedError, CarrierUnavailableError
from modellbahn.modules.sales.domain.labels import LabelAddress
from modellbahn.modules.sales.infrastructure.returns import (
    DHL_RETURNS_SANDBOX_URL,
    SANDBOX_RECEIVER,
    DhlReturns,
    NoReturns,
    TestReturns,
    build_returns,
)
from modellbahn.platform.config import CarrierMode, Settings
from tests.unit.test_platform_basics import IMPRINT

PDF = b"%PDF-1.4\n%%EOF"
PNG = b"\x89PNG\r\n\x1a\nfake"
CUSTOMER = LabelAddress(
    name="Erika Mustermann",
    street="Bahnhofstraße",
    house_number="12a",
    postal_code="38707",
    city="Altenau",
    country="DEU",
)


def request() -> ReturnRequest:
    return ReturnRequest(reference="MB-2026-00042", shipper=CUSTOMER, weight_g=800)


def returns(handle: httpx.MockTransport) -> DhlReturns:
    return DhlReturns(
        api_key="key",
        username="user",
        password="secret",
        receiver_id="deu",
        base_url=DHL_RETURNS_SANDBOX_URL,
        transport=handle,
    )


async def test_dhl_books_a_return_label_with_pdf_and_qr_code() -> None:
    seen: list[httpx.Request] = []

    def handle(sent: httpx.Request) -> httpx.Response:
        seen.append(sent)
        return httpx.Response(
            201,
            json={
                "shipmentNo": "999990062340",
                "label": {"b64": base64.b64encode(PDF).decode()},
                "qrLabel": {"b64": base64.b64encode(PNG).decode()},
                "routingCode": "40327653113+99000933090010",
            },
        )

    booked = await returns(httpx.MockTransport(handle)).book_return(request())

    assert booked.shipment_number == "999990062340"
    assert booked.document == PDF
    assert booked.qr_code == PNG
    sent = seen[0]
    assert sent.url.path.endswith("/returns/v1/orders")
    assert sent.url.params["labelType"] == "BOTH"
    body = json.loads(sent.content)
    assert body["receiverId"] == "deu"
    assert body["customerReference"] == "MB-2026-00042"
    assert body["shipper"] == {
        "name1": "Erika Mustermann",
        "addressStreet": "Bahnhofstraße",
        "addressHouse": "12a",
        "postalCode": "38707",
        "city": "Altenau",
        "country": "DEU",
    }
    assert body["itemWeight"] == {"uom": "g", "value": 800}


async def test_dhl_refusing_says_why() -> None:
    def handle(_: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"title": "Bad Request", "detail": "Unknown receiverId"})

    with pytest.raises(CarrierRejectedError) as raised:
        await returns(httpx.MockTransport(handle)).book_return(request())
    assert raised.value.reason == "Unknown receiverId"


async def test_dhl_down_is_unavailable() -> None:
    def handle(_: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    with pytest.raises(CarrierUnavailableError):
        await returns(httpx.MockTransport(handle)).book_return(request())


async def test_a_label_without_pdf_is_refused() -> None:
    def handle(_: httpx.Request) -> httpx.Response:
        return httpx.Response(201, json={"shipmentNo": "1"})

    with pytest.raises(CarrierRejectedError):
        await returns(httpx.MockTransport(handle)).book_return(request())


async def test_the_test_carrier_draws_a_pdf() -> None:
    booked = await TestReturns().book_return(request())
    assert booked.document.startswith(b"%PDF")
    assert booked.qr_code is None


def test_settings_pick_the_return_carrier() -> None:
    assert isinstance(build_returns(Settings()), NoReturns)
    assert isinstance(build_returns(Settings(dhl_mode=CarrierMode.TEST)), TestReturns)
    sandbox = build_returns(Settings(dhl_mode=CarrierMode.SANDBOX, dhl_api_key=SecretStr("k")))
    assert isinstance(sandbox, DhlReturns)
    assert SANDBOX_RECEIVER == "deu"
    production = {
        "dhl_mode": CarrierMode.PRODUCTION,
        "dhl_api_key": SecretStr("k"),
        "dhl_username": "user",
        "dhl_password": SecretStr("pw"),
        "dhl_ekp": "1234567890",
        **IMPRINT,
    }
    # No receiver ID yet: DHL Retoure is not in the contract, the Stellwerk offers none.
    assert isinstance(build_returns(Settings(**production)), NoReturns)
    with_receiver = build_returns(Settings(**production, dhl_return_receiver_id="deu"))
    assert isinstance(with_receiver, DhlReturns)
    assert with_receiver.books_returns
