"""Use cases of the fair's iPad (ADR 0058): start it, recognise it, end it."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime
from uuid import UUID

from modellbahn.modules.sales.application.cart import CartView, price_cart
from modellbahn.modules.sales.application.common import UnitOfWorkFactory
from modellbahn.modules.sales.application.mails import SHOP_TIME_ZONE
from modellbahn.modules.sales.domain.errors import KioskNotActiveError, WishNotFoundError
from modellbahn.modules.sales.domain.events import FairWishNoted
from modellbahn.modules.sales.domain.kiosks import FairWish, Kiosk, WishSource
from modellbahn.modules.sales.domain.model import Cart, Totals, shipping_zone
from modellbahn.platform.clock import Clock
from modellbahn.platform.security import generate_token, hash_token


class KioskService:
    def __init__(self, *, uow_factory: UnitOfWorkFactory, clock: Clock) -> None:
        self._uow = uow_factory
        self._clock = clock

    async def start(self, staff_id: UUID) -> tuple[str, datetime]:
        """A new kiosk token for the device in the staff member's hand, and when it ends."""
        token = generate_token()
        kiosk = Kiosk.start(token_hash=hash_token(token), staff_id=staff_id, now=self._clock.now())
        async with self._uow() as uow:
            uow.kiosks.add(kiosk)
            await uow.commit()
        return token, kiosk.expires_at

    async def check(self, token: str | None) -> Kiosk:
        """The running kiosk of this token; ``KioskNotActiveError`` otherwise."""
        if not token:
            raise KioskNotActiveError
        async with self._uow() as uow:
            kiosk = await uow.kiosks.by_token_hash(hash_token(token))
        if kiosk is None or not kiosk.is_active(self._clock.now()):
            raise KioskNotActiveError
        return kiosk

    async def end(self, token: str | None) -> None:
        """The staff take the device back; the token opens nothing any more."""
        if not token:
            return
        async with self._uow() as uow:
            kiosk = await uow.kiosks.by_token_hash(hash_token(token))
            if kiosk is not None:
                kiosk.end(self._clock.now())
                await uow.commit()

    async def quote(self, lines: Sequence[tuple[UUID, int]], country_code: str) -> CartView:
        """What the picked articles cost today, shipped to ``country_code``; nothing is kept."""
        now = self._clock.now()
        cart = Cart.start(now)
        for variant_id, quantity in lines:
            cart.set_quantity(variant_id, quantity, now)
        zone = shipping_zone(country_code)
        async with self._uow() as uow:
            view = await price_cart(uow, cart)
        subtotal = sum(item.line_total_cents for item in view.items if item.available)
        return replace(view, cart_id=None, totals=Totals.of(subtotal, zone), shipping_zone=zone)

    async def fair_name(self) -> str | None:
        """Today's fair, or the next one: the heading of the iPad's page."""
        today = self._clock.now().astimezone(SHOP_TIME_ZONE).date()
        async with self._uow() as uow:
            fair = await uow.fairs.next_fair(today)
        return fair.name if fair is not None else None

    async def wish(self, kiosk: Kiosk, *, name: str, email: str, phone: str, text: str) -> FairWish:
        """Note a model the shop does not offer; the team gets back to the customer."""
        return await self.note_wish(
            "fair", name=name, email=email, phone=phone, text=text, kiosk_id=kiosk.id
        )

    async def note_wish(
        self,
        source: WishSource,
        *,
        name: str,
        email: str,
        phone: str,
        text: str,
        kiosk_id: UUID | None = None,
    ) -> FairWish:
        """A Sonderwunsch from anywhere; the customer gets a confirmation by e-mail."""
        wish = FairWish.note(
            source=source,
            kiosk_id=kiosk_id,
            name=name,
            email=email,
            phone=phone,
            text=text,
            now=self._clock.now(),
        )
        async with self._uow() as uow:
            uow.kiosks.add_wish(wish)
            uow.publish(FairWishNoted(aggregate_id=wish.id, occurred_at=wish.created_at))
            await uow.commit()
        return wish

    async def wishes(self, limit: int = 100) -> list[FairWish]:
        async with self._uow() as uow:
            return await uow.kiosks.wishes(limit)

    async def mark_wish_done(self, wish_id: UUID) -> FairWish:
        async with self._uow() as uow:
            wish = await uow.kiosks.wish(wish_id)
            if wish is None:
                raise WishNotFoundError
            wish.mark_done(self._clock.now())
            await uow.commit()
            return wish
