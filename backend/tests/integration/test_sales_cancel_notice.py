"""Every cancellation reaches the team by mail and WhatsApp: which order, who cancelled."""

from datetime import timedelta
from uuid import UUID

import pytest

from modellbahn.modules.catalog.application.services import CatalogService
from modellbahn.modules.media.application.services import MediaService
from modellbahn.modules.sales.application.cart import CartService
from modellbahn.modules.sales.application.checkout import CheckoutService
from modellbahn.modules.sales.application.common import UnitOfWorkFactory as SalesUnitOfWorkFactory
from modellbahn.modules.sales.application.handlers import SalesHandlers
from modellbahn.modules.sales.application.invoices import InvoiceService
from modellbahn.modules.sales.application.orders import OrderService
from modellbahn.modules.sales.application.ports import PaymentGateway
from modellbahn.modules.sales.domain.model import BANK_TRANSFER_TIMEOUT, PAYMENT_TIMEOUT
from modellbahn.platform.clock import FixedClock
from modellbahn.platform.mail import InMemoryMailer
from tests.conftest import PUBLIC_BASE_URL, SHOP_EMAIL, SHOP_NAME, TEST_BANK, Deliver
from tests.integration.test_sales_bank_transfer import by_transfer
from tests.media_support import InMemoryMediaStorage
from tests.sales_support import FakeSumUp, shop_product, variant_id
from tests.support import mails_to

TEAM = "team@example.de"


class RecordingMessenger:
    def __init__(self) -> None:
        self.sent: list[str] = []

    async def send(self, text: str) -> None:
        self.sent.append(text)


@pytest.fixture
def messenger() -> RecordingMessenger:
    return RecordingMessenger()


@pytest.fixture
def payment_gateway() -> PaymentGateway:
    return FakeSumUp()


@pytest.fixture
def sales_handlers(
    sales_uow: SalesUnitOfWorkFactory,
    mailer: InMemoryMailer,
    clock: FixedClock,
    invoices: InvoiceService,
    messenger: RecordingMessenger,
) -> SalesHandlers:
    return SalesHandlers(
        uow_factory=sales_uow,
        mailer=mailer,
        clock=clock,
        public_base_url=PUBLIC_BASE_URL,
        shop_name=SHOP_NAME,
        shop_email=SHOP_EMAIL,
        bank_account=TEST_BANK,
        invoices=invoices,
        team_emails=(TEAM,),
        team_messenger=messenger,
    )


@pytest.fixture
async def painted(
    catalog: CatalogService,
    media: MediaService,
    media_storage: InMemoryMediaStorage,
    deliver: Deliver,
) -> UUID:
    return variant_id(await shop_product(catalog, media, media_storage, deliver), "H0", "painted")


async def test_the_team_hears_who_cancelled_in_the_stellwerk(
    carts: CartService,
    checkout: CheckoutService,
    orders: OrderService,
    deliver: Deliver,
    mailer: InMemoryMailer,
    messenger: RecordingMessenger,
    painted: UUID,
) -> None:
    order = await by_transfer(carts, checkout, painted)
    await orders.cancel(order.id, note="Kunde hat angerufen", by="Hannes Roeseler")
    await deliver()
    (mail,) = mails_to(mailer, TEAM)
    assert mail.subject.startswith(f"Storno: {order.number}")
    assert "im Stellwerk von Hannes Roeseler" in mail.text
    assert "Kunde hat angerufen" in mail.text
    assert f"{PUBLIC_BASE_URL}/admin/bestellungen/{order.id}" in mail.text
    (note,) = messenger.sent
    assert order.number in note
    assert "Hannes Roeseler" in note
    assert order.email not in note


async def test_the_team_hears_of_an_automatic_cancellation(
    carts: CartService,
    checkout: CheckoutService,
    orders: OrderService,
    clock: FixedClock,
    deliver: Deliver,
    mailer: InMemoryMailer,
    messenger: RecordingMessenger,
    painted: UUID,
) -> None:
    await by_transfer(carts, checkout, painted)
    clock.advance(PAYMENT_TIMEOUT + BANK_TRANSFER_TIMEOUT + timedelta(hours=1))
    assert await orders.cancel_overdue() == 1
    await deliver()
    (mail,) = mails_to(mailer, TEAM)
    assert "Vorkasse nicht innerhalb von zehn Tagen bezahlt" in mail.text
    assert len(messenger.sent) == 1
