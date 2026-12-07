"""The fair's iPad (ADR 0057): a device the staff hand to customers to order themselves.

A staff member starts it in the Stellwerk; the device then carries a kiosk token instead of
the staff session. The token opens nothing but the order form, and ends after a fair day.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final
from uuid import UUID

from modellbahn.platform.ids import new_id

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
