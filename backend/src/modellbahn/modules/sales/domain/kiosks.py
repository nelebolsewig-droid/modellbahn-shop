"""The fair's iPad (ADR 0058): a device the staff hand to customers to order themselves.

A staff member starts it in the Stellwerk; the device then carries a kiosk token instead of
the staff session. The token opens nothing but the order form, and ends after a fair day.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final, Literal
from uuid import UUID

from modellbahn.modules.sales.domain.errors import InvalidFieldError
from modellbahn.platform.ids import new_id

WISH_TEXT_MAX_LENGTH: Final = 2000
WISH_FIELD_MAX_LENGTH: Final = 200
WishSource = Literal["fair", "shop", "phone"]
"""Where a Sonderwunsch came from: the fair's iPad, the shop's page, or a call/WhatsApp."""
WISH_SOURCES: Final[tuple[WishSource, ...]] = ("fair", "shop", "phone")
KIOSK_LIFETIME: Final = timedelta(hours=16)
"""One fair day, with setting up and packing away."""


@dataclass(eq=False)
class Kiosk:
    id: UUID
    token_hash: str
    started_by: UUID
    started_at: datetime
    expires_at: datetime
    ended_at: datetime | None = None

    @classmethod
    def start(cls, *, token_hash: str, staff_id: UUID, now: datetime) -> "Kiosk":
        return cls(
            id=new_id(),
            token_hash=token_hash,
            started_by=staff_id,
            started_at=now,
            expires_at=now + KIOSK_LIFETIME,
        )

    def is_active(self, now: datetime) -> bool:
        return self.ended_at is None and now < self.expires_at

    def end(self, now: datetime) -> None:
        if self.ended_at is None:
            self.ended_at = now


def _clean(value: str, field: str, max_length: int, *, required: bool = True) -> str:
    cleaned = value.strip()
    if required and not cleaned:
        raise InvalidFieldError(field, "required", "must not be empty")
    if len(cleaned) > max_length:
        raise InvalidFieldError(field, "too_long", f"at most {max_length} characters")
    return cleaned


@dataclass(eq=False)
class FairWish:
    """A model the shop does not offer (Sonderwunsch), from the fair, the shop or the phone.

    No price, no order: the team gets back to the customer (ADR 0058).
    """

    id: UUID
    kiosk_id: UUID | None
    source: WishSource
    name: str
    email: str
    phone: str
    text: str
    created_at: datetime
    done_at: datetime | None = None

    @classmethod
    def note(
        cls,
        *,
        source: WishSource,
        name: str,
        email: str,
        phone: str,
        text: str,
        now: datetime,
        kiosk_id: UUID | None = None,
    ) -> "FairWish":
        cleaned_email = _clean(email, "email", WISH_FIELD_MAX_LENGTH)
        if "@" not in cleaned_email:
            raise InvalidFieldError("email", "invalid", "not an e-mail address")
        return cls(
            id=new_id(),
            kiosk_id=kiosk_id,
            source=source,
            name=_clean(name, "name", WISH_FIELD_MAX_LENGTH),
            email=cleaned_email,
            phone=_clean(phone, "phone", WISH_FIELD_MAX_LENGTH, required=False),
            text=_clean(text, "text", WISH_TEXT_MAX_LENGTH),
            created_at=now,
        )

    def mark_done(self, now: datetime) -> None:
        if self.done_at is None:
            self.done_at = now
