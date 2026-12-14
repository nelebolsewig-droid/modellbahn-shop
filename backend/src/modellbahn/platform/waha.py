"""WhatsApp group notes through our own WAHA container (ADR 0062).

WAHA ("WhatsApp HTTP API", engine NOWEB) runs as service ``whatsapp`` in the stack and is
linked once, like WhatsApp Web, to a second phone number of the shop. That account sits
in the team's group and posts the morning overview there. Unofficial: WhatsApp may block
the number at any time, so only internal notes go this way, no customer data.
"""

import contextlib
from collections.abc import Sequence
from typing import Any, Final

import httpx
import structlog

_logger = structlog.get_logger(__name__)

SESSION: Final = "default"
"""WAHA Core knows one session only."""


class WahaError(Exception):
    """WAHA answered with an error; the message is WAHA's own, for the command line."""


def parse_group_ids(raw: str) -> tuple[str, ...]:
    """``120363…@g.us, 120363…@g.us`` → the group ids; blanks, duplicates and junk skipped."""
    found: dict[str, None] = {}
    for entry in raw.split(","):
        if (group := entry.strip()).endswith("@g.us"):
            found.setdefault(group)
    return tuple(found)


class WahaClient:
    """The few WAHA calls the shop needs: link the number, find the group, send."""

    def __init__(
        self,
        url: str,
        api_key: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._url = url.rstrip("/")
        self._headers = {"X-Api-Key": api_key} if api_key else {}
        self._transport = transport

    async def _call(self, method: str, path: str, **kwargs: Any) -> Any:
        async with httpx.AsyncClient(
            base_url=self._url,
            headers=self._headers,
            timeout=httpx.Timeout(30.0),
            transport=self._transport,
        ) as client:
            try:
                response = await client.request(method, path, **kwargs)
            except httpx.HTTPError as exc:
                reason = type(exc).__name__
                raise WahaError(f"WhatsApp-Dienst nicht erreichbar ({reason}).") from exc
        if response.is_error:
            raise WahaError(f"WhatsApp-Dienst antwortet {response.status_code}: {response.text}")
        return response.json() if response.content else None

    async def status(self) -> str:
        """STARTING, SCAN_QR_CODE (not linked), WORKING (linked), FAILED or STOPPED."""
        body = await self._call("GET", f"/api/sessions/{SESSION}")
        return str(body.get("status", "UNBEKANNT"))

    async def request_code(self, phone: str) -> str:
        """The 8-letter code to type on the phone, e.g. ``ABCD-EFGH``."""
        digits = "".join(ch for ch in phone if ch.isdigit())
        if digits.startswith("00"):
            digits = digits[2:]
        elif digits.startswith("0"):
            digits = "49" + digits[1:]  # a German number without country code
        body = await self._call(
            "POST", f"/api/{SESSION}/auth/request-code", json={"phoneNumber": digits}
        )
        return str(body["code"])

    async def group_from_invite(self, link: str) -> tuple[str, str]:
        """Joins the group of an invite link (if not in it yet): its id and name."""
        info = await self._call(
            "GET", f"/api/{SESSION}/groups/join-info", params={"code": link.strip()}
        )
        group_id, name = str(info["id"]), str(info.get("subject", ""))
        # Already a member: WhatsApp refuses a second join, and the id stays right.
        with contextlib.suppress(WahaError):
            await self._call("POST", f"/api/{SESSION}/groups/join", json={"code": link.strip()})
        return group_id, name

    async def send_text(self, chat_id: str, text: str) -> None:
        await self._call(
            "POST",
            "/api/sendText",
            json={"session": SESSION, "chatId": chat_id, "text": text, "linkPreview": False},
        )


class WahaGroups:
    """Messenger: the same note into every group; a failure is logged, never raised."""

    def __init__(self, client: WahaClient, group_ids: Sequence[str]) -> None:
        self._client = client
        self._group_ids = tuple(group_ids)

    async def send(self, text: str) -> None:
        for group_id in self._group_ids:
            try:
                await self._client.send_text(group_id, text)
            except WahaError as exc:
                _logger.warning("waha.send_failed", group=group_id[-9:], error=str(exc)[:200])
