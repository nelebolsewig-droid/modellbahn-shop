"""Return labels behind the ``ReturnCarrier`` port (ADR 0057).

* :class:`DhlReturns`: DHL's Parcel DE Returns API (version 1), "DHL Retoure".
* :class:`TestReturns`: draws a label itself, marked as a test, for development.
* :class:`NoReturns`: the contract has no returns yet; the Stellwerk offers none.
"""

import base64
import binascii
import secrets
from typing import Any, Final

import httpx
import structlog

from modellbahn.modules.sales.application.ports import (
    BookedReturn,
    LabelRequest,
    ReturnCarrier,
    ReturnRequest,
)
from modellbahn.modules.sales.domain.errors import (
    CarrierRejectedError,
    CarrierUnavailableError,
)
from modellbahn.modules.sales.domain.labels import ShippingProduct
from modellbahn.modules.sales.infrastructure.carriers import (
    DHL,
    SANDBOX_PASSWORD,
    SANDBOX_USER,
    TEST_SHIPPER,
    draw_test_label,
    shipper_of,
)
from modellbahn.platform.config import CarrierMode, Settings

DHL_RETURNS_SANDBOX_URL: Final = "https://api-sandbox.dhl.com/parcel/de/shipping/returns/v1"
DHL_RETURNS_PRODUCTION_URL: Final = "https://api-eu.dhl.com/parcel/de/shipping/returns/v1"
SANDBOX_RECEIVER: Final = "deu"
# PDF to print and QR code for the counter: the customer chooses.
LABEL_TYPE: Final = "BOTH"
_REASON_MAX: Final = 400

_logger = structlog.get_logger(__name__)


class NoReturns:
    @property
    def name(self) -> str:
        return DHL

    @property
    def books_returns(self) -> bool:
        return False

    async def book_return(self, request: ReturnRequest) -> BookedReturn:
        raise CarrierUnavailableError

    async def aclose(self) -> None:
        return


class TestReturns:
    """A return label drawn by the shop, marked as a test; nothing leaves the server."""

    __test__ = False  # a carrier, not a pytest class

    def __init__(self) -> None:
        self.requests: list[ReturnRequest] = []

    @property
    def name(self) -> str:
        return DHL

    @property
    def books_returns(self) -> bool:
        return True

    async def book_return(self, request: ReturnRequest) -> BookedReturn:
        self.requests.append(request)
        number = "9" + "".join(secrets.choice("0123456789") for _ in range(11))
        document = draw_test_label(
            LabelRequest(
                reference=request.reference,
                product=ShippingProduct.PARCEL,
                shipper=request.shipper,
                consignee=TEST_SHIPPER,
                weight_g=request.weight_g,
            ),
            number,
        )
        return BookedReturn(shipment_number=number, document=document, qr_code=None)

    async def aclose(self) -> None:
        return


class DhlReturns:
    """DHL Parcel DE Returns API v1: one return label per call, PDF and QR code."""

    def __init__(
        self,
        *,
        api_key: str,
        username: str,
        password: str,
        receiver_id: str,
        base_url: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._receiver_id = receiver_id
        self._client = httpx.AsyncClient(
            base_url=base_url,
            headers={
                "dhl-api-key": api_key,
                "Accept": "application/json",
                "Accept-Language": "de-DE",
            },
            auth=httpx.BasicAuth(username, password),
            timeout=httpx.Timeout(30.0),
            transport=transport,
        )

    @property
    def name(self) -> str:
        return DHL

    @property
    def books_returns(self) -> bool:
        return True

    async def aclose(self) -> None:
        await self._client.aclose()

    def _order(self, request: ReturnRequest) -> dict[str, Any]:
        customer = request.shipper
        shipper: dict[str, str] = {
            "name1": customer.name[:50],
            "addressStreet": customer.street[:50],
            "postalCode": customer.postal_code,
            "city": customer.city[:40],
            "country": customer.country,
        }
        if customer.house_number:
            shipper["addressHouse"] = customer.house_number[:10]
        return {
            "receiverId": self._receiver_id,
            "customerReference": request.reference[:30],
            "shipmentReference": request.reference[:30],
            "shipper": shipper,
            "itemWeight": {"uom": "g", "value": request.weight_g},
        }

    async def book_return(self, request: ReturnRequest) -> BookedReturn:
        try:
            response = await self._client.post(
                "/orders", params={"labelType": LABEL_TYPE}, json=self._order(request)
            )
        except httpx.HTTPError as exc:
            _logger.warning("sales.dhl_returns.unreachable", error=type(exc).__name__)
            raise CarrierUnavailableError from exc
        try:
            body = response.json()
        except ValueError:
            body = {}
        data: dict[str, Any] = body if isinstance(body, dict) else {}
        if response.status_code >= 500:  # noqa: PLR2004
            _logger.error("sales.dhl_returns.error", status=response.status_code)
            raise CarrierUnavailableError
        if response.status_code >= 400:  # noqa: PLR2004
            reason = _reason(data) or str(response.status_code)
            _logger.error("sales.dhl_returns.refused", status=response.status_code, reason=reason)
            raise CarrierRejectedError(reason)
        number = str(data.get("shipmentNo") or "")
        document = _decoded(data.get("label"))
        if not number or not document:
            _logger.error("sales.dhl_returns.label_incomplete", fields=sorted(data))
            raise CarrierRejectedError("DHL hat kein vollständiges Retourenlabel geschickt.")
        _logger.info("sales.dhl_returns.label", order=request.reference, shipment=number)
        return BookedReturn(
            shipment_number=number,
            document=document,
            qr_code=_decoded(data.get("qrLabel")) or None,
        )


def _decoded(label: object) -> bytes:
    encoded = str(label.get("b64") or "") if isinstance(label, dict) else ""
    try:
        return base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        return b""


def _reason(data: dict[str, Any]) -> str:
    status = data.get("status")
    detail = data.get("detail") or (status.get("detail") if isinstance(status, dict) else "")
    title = data.get("title") or (status.get("title") if isinstance(status, dict) else "")
    return str(detail or title or "")[:_REASON_MAX]


def build_returns(settings: Settings) -> ReturnCarrier:
    """Return labels as ``MB_DHL_MODE`` says, once DHL Retoure has a receiver ID."""
    match settings.dhl_mode:
        case CarrierMode.OFF:
            return NoReturns()
        case CarrierMode.TEST:
            return TestReturns()
        case CarrierMode.SANDBOX:
            return DhlReturns(
                api_key=settings.dhl_api_key.get_secret_value(),
                username=SANDBOX_USER,
                password=SANDBOX_PASSWORD,
                receiver_id=SANDBOX_RECEIVER,
                base_url=settings.dhl_returns_api_url or DHL_RETURNS_SANDBOX_URL,
            )
        case CarrierMode.PRODUCTION:
            if not settings.dhl_return_receiver_id.strip() or shipper_of(settings) is None:
                return NoReturns()
            return DhlReturns(
                api_key=settings.dhl_api_key.get_secret_value(),
                username=settings.dhl_username,
                password=settings.dhl_password.get_secret_value(),
                receiver_id=settings.dhl_return_receiver_id.strip(),
                base_url=settings.dhl_returns_api_url or DHL_RETURNS_PRODUCTION_URL,
            )
