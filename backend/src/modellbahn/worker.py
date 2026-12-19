"""The worker process: ``python -m modellbahn.worker`` dispatches the outbox until SIGTERM."""

import asyncio
import signal
from datetime import timedelta
from functools import partial
from typing import Final

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

# Modules whose events the worker only forwards (no handler here) are imported for their
# event classes: the dispatcher must deserialize every event type in the outbox.
from modellbahn.modules.catalog.contracts import events as catalog_events
from modellbahn.modules.identity.application.handlers import IdentityMailHandlers
from modellbahn.modules.identity.infrastructure.mapping import (
    start_mappers as start_identity_mappers,
)
from modellbahn.modules.identity.infrastructure.repositories import SqlIdentityUnitOfWork
from modellbahn.modules.inventory.application.allocation import AllocationService
from modellbahn.modules.inventory.application.common import UnitOfWorkFactory
from modellbahn.modules.inventory.application.handlers import InventoryHandlers
from modellbahn.modules.inventory.application.parts import PartStoreService
from modellbahn.modules.inventory.application.till import TillService
from modellbahn.modules.inventory.infrastructure.repositories import inventory_uow_factory
from modellbahn.modules.inventory.infrastructure.till import build_till
from modellbahn.modules.manufacturing.application.automation import AutoPlanner
from modellbahn.modules.manufacturing.application.handlers import ManufacturingHandlers
from modellbahn.modules.manufacturing.contracts import events as manufacturing_events
from modellbahn.modules.manufacturing.infrastructure.repositories import (
    manufacturing_uow_factory,
)
from modellbahn.modules.marketplace.application.handlers import MarketplaceHandlers
from modellbahn.modules.marketplace.contracts import events as marketplace_events
from modellbahn.modules.marketplace.infrastructure.setup import build_marketplace
from modellbahn.modules.media.application.handlers import MediaProcessingHandlers
from modellbahn.modules.media.application.ports import ImageProcessor, MediaStorage
from modellbahn.modules.media.application.services import MediaService
from modellbahn.modules.media.infrastructure.imaging import PillowImageProcessor
from modellbahn.modules.media.infrastructure.mapping import start_mappers as start_media_mappers
from modellbahn.modules.media.infrastructure.repositories import SqlMediaUnitOfWork
from modellbahn.modules.media.infrastructure.storage import S3MediaStorage
from modellbahn.modules.media.infrastructure.studio import default_studio
from modellbahn.modules.media.infrastructure.studio_gate import MemoryStudioGate
from modellbahn.modules.newsletter.application.handlers import NewsletterHandlers
from modellbahn.modules.newsletter.application.issues import IssueService, IssueWriter
from modellbahn.modules.newsletter.application.subscriptions import (
    SubscriptionService as NewsletterSubscriptionService,
)
from modellbahn.modules.newsletter.infrastructure.mapping import (
    start_mappers as start_newsletter_mappers,
)
from modellbahn.modules.newsletter.infrastructure.repositories import newsletter_uow_factory
from modellbahn.modules.sales.application.cart import CartService
from modellbahn.modules.sales.application.digest import MorningDigest
from modellbahn.modules.sales.application.handlers import SalesHandlers
from modellbahn.modules.sales.application.invoices import InvoiceService
from modellbahn.modules.sales.application.labels import ShippingLabelService
from modellbahn.modules.sales.application.marketplace import MarketplaceIntake
from modellbahn.modules.sales.application.orders import OrderService
from modellbahn.modules.sales.application.payments import PaymentService
from modellbahn.modules.sales.application.withdrawals import RefundReminder, WithdrawalAutomation
from modellbahn.modules.sales.infrastructure.carriers import build_carrier, shipper_of
from modellbahn.modules.sales.infrastructure.invoices import ReportLabInvoiceRenderer, issuer_of
from modellbahn.modules.sales.infrastructure.payments import build_payment_gateway
from modellbahn.modules.sales.infrastructure.repositories import sales_uow_factory
from modellbahn.modules.site.application.handlers import SiteHandlers
from modellbahn.modules.site.application.subscriptions import SubscriptionService
from modellbahn.modules.site.infrastructure.mapping import start_mappers as start_site_mappers
from modellbahn.modules.site.infrastructure.repositories import site_uow_factory
from modellbahn.platform.clock import Clock, SystemClock
from modellbahn.platform.config import Settings
from modellbahn.platform.db import asyncpg_dsn, create_engine, create_session_factory
from modellbahn.platform.events import event_registry
from modellbahn.platform.logging import configure_logging
from modellbahn.platform.mail import Mailer, SmtpMailer
from modellbahn.platform.outbox import HandlerRegistry, OutboxDispatcher
from modellbahn.platform.periodic import PeriodicJob, run_periodically
from modellbahn.platform.telegram import TelegramBot
from modellbahn.platform.waha import WahaClient, WahaGroups
from modellbahn.platform.whatsapp import Broadcast, CallMeBotWhatsApp, Messenger

# Named explicitly: under "python -m" this module is called __main__.
_logger = structlog.get_logger("modellbahn.worker")

STALE_UPLOAD_SWEEP_INTERVAL: Final = timedelta(hours=1)
OVERDUE_ORDER_SWEEP_INTERVAL: Final = timedelta(minutes=15)
PAYMENT_REMINDER_SWEEP_INTERVAL: Final = timedelta(minutes=30)
PENDING_PAYMENT_CHECK_INTERVAL: Final = timedelta(minutes=2)
REFUND_REMINDER_INTERVAL: Final = timedelta(days=1)
EXPIRED_CART_SWEEP_INTERVAL: Final = timedelta(hours=6)
PENDING_SUBSCRIPTION_SWEEP_INTERVAL: Final = timedelta(hours=6)
EBAY_LISTING_SYNC_INTERVAL: Final = timedelta(minutes=1)
EBAY_ORDER_FETCH_INTERVAL: Final = timedelta(minutes=2)
# The SumUp app's sales book their pieces out about a minute after payment (ADR 0041).
TILL_FETCH_INTERVAL: Final = timedelta(minutes=1)
# A safety net for automatic planning: a bill of materials entered or a printer back in
# service after the order came in still gets its plates (ADR 0034).
AUTOPLAN_INTERVAL: Final = timedelta(hours=1)
# How often the worker asks whether this morning's mail „Heute dran“ is due.
MORNING_DIGEST_CHECK_INTERVAL: Final = timedelta(minutes=10)
NEWSLETTER_CHECK_INTERVAL: Final = timedelta(hours=1)
# The marketplace's events stay readable with MB_EBAY_MODE=off (the setting may change).
FORWARDED_EVENT_MODULES: Final = (catalog_events, marketplace_events, manufacturing_events)


async def run_worker(
    settings: Settings,
    stop: asyncio.Event,
    *,
    mailer: Mailer | None = None,
    media_storage: MediaStorage | None = None,
    image_processor: ImageProcessor | None = None,
) -> None:
    """Wire the handlers and jobs of all modules and run them until ``stop`` is set."""
    engine = create_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    start_identity_mappers()
    start_media_mappers()
    start_site_mappers()
    clock = SystemClock()
    storage = media_storage or S3MediaStorage.from_settings(settings)
    media_uow = partial(SqlMediaUnitOfWork, session_factory)
    sales_uow = sales_uow_factory(session_factory, public_base_url=settings.media_public_base_url)
    mailer = mailer or SmtpMailer(settings)

    handlers = HandlerRegistry()
    IdentityMailHandlers(
        uow_factory=partial(SqlIdentityUnitOfWork, session_factory),
        mailer=mailer,
        clock=clock,
        public_base_url=settings.public_base_url,
        shop_name=settings.shop_name,
        sender=settings.imprint.mail_footer(),
    ).register(handlers)
    # Invoices when an order ships, corrections when money goes back after (ADR 0038).
    invoice_service = InvoiceService(
        uow_factory=sales_uow,
        clock=clock,
        renderer=ReportLabInvoiceRenderer(shop_name=settings.shop_name),
        issuer=issuer_of(settings),
    )
    invoice_service.register(handlers)
    SalesHandlers(
        uow_factory=sales_uow,
        mailer=mailer,
        clock=clock,
        public_base_url=settings.public_base_url,
        shop_name=settings.shop_name,
        sender=settings.imprint.mail_footer(),
        shop_email=settings.imprint.email,
        bank_account=settings.bank_account,
        invoices=invoice_service,
        team_emails=settings.digest_recipients,
        team_messenger=_digest_messenger(settings),
    ).register(handlers)
    site_uow = site_uow_factory(session_factory)
    SiteHandlers(
        uow_factory=site_uow,
        mailer=mailer,
        clock=clock,
        public_base_url=settings.public_base_url,
        shop_name=settings.shop_name,
        sender=settings.imprint.mail_footer(),
    ).register(handlers)
    MarketplaceIntake(uow_factory=sales_uow, clock=clock).register(handlers)
    marketplace = build_marketplace(settings, session_factory, clock)
    if marketplace is not None:
        MarketplaceHandlers(
            uow_factory=marketplace.uow_factory, orders=marketplace.orders, clock=clock
        ).register(handlers)
    inventory_uow = inventory_uow_factory(session_factory)
    InventoryHandlers(
        allocation=AllocationService(uow_factory=inventory_uow, clock=clock),
        parts=PartStoreService(uow_factory=inventory_uow, clock=clock),
    ).register(handlers)
    jobs: list[PeriodicJob] = [
        *_newsletter(settings, session_factory, clock, mailer, handlers),
        *_automation(settings, session_factory, clock, handlers),
        *_till_jobs(settings, inventory_uow, clock),
    ]
    MediaProcessingHandlers(
        uow_factory=media_uow,
        storage=storage,
        processor=image_processor
        or PillowImageProcessor(studio=default_studio(settings.studio_model_path)),
        clock=clock,
        studio_gate=MemoryStudioGate(
            min_free_mb=settings.studio_min_free_mb,
            warmup=timedelta(seconds=settings.studio_warmup_seconds),
            pause=timedelta(seconds=settings.studio_pause_seconds),
            max_wait=timedelta(seconds=settings.studio_max_wait_seconds),
        ),
    ).register(handlers)
    media_service = MediaService(uow_factory=media_uow, storage=storage, clock=clock)
    payment_gateway = build_payment_gateway(settings)
    order_service = OrderService(uow_factory=sales_uow, clock=clock, gateway=payment_gateway)
    payment_service = PaymentService(uow_factory=sales_uow, clock=clock, gateway=payment_gateway)
    # A cancelled order's label is cancelled at the carrier too (ADR 0023).
    carrier = build_carrier(settings)
    ShippingLabelService(
        uow_factory=sales_uow,
        clock=clock,
        carrier=carrier,
        shipper=shipper_of(settings),
        default_weight_g=settings.dhl_default_weight_g,
    ).register(handlers)
    # A withdrawal before dispatch cancels and refunds by itself (ADR 0020).
    WithdrawalAutomation(orders=order_service).register(handlers)
    refund_reminder = RefundReminder(
        uow_factory=sales_uow,
        clock=clock,
        mailer=mailer,
        shop_email=settings.imprint.email,
        public_base_url=settings.public_base_url,
        shop_name=settings.shop_name,
        sender=settings.imprint.mail_footer(),
    )
    cart_service = CartService(uow_factory=sales_uow, clock=clock)
    jobs += [
        PeriodicJob(
            name="media.purge_stale_uploads",
            interval=STALE_UPLOAD_SWEEP_INTERVAL,
            run=media_service.purge_stale_uploads,
        ),
        PeriodicJob(
            name="sales.cancel_overdue_orders",
            interval=OVERDUE_ORDER_SWEEP_INTERVAL,
            run=order_service.cancel_overdue,
        ),
        PeriodicJob(
            name="sales.remind_unpaid_orders",
            interval=PAYMENT_REMINDER_SWEEP_INTERVAL,
            run=order_service.remind_unpaid,
        ),
        PeriodicJob(
            name="sales.reconcile_payments",
            interval=PENDING_PAYMENT_CHECK_INTERVAL,
            run=payment_service.reconcile,
        ),
        PeriodicJob(
            name="sales.remind_refunds",
            interval=REFUND_REMINDER_INTERVAL,
            run=refund_reminder.remind,
        ),
        PeriodicJob(
            name="sales.purge_expired_carts",
            interval=EXPIRED_CART_SWEEP_INTERVAL,
            run=cart_service.purge_expired,
        ),
        PeriodicJob(
            name="sales.morning_digest",
            interval=MORNING_DIGEST_CHECK_INTERVAL,
            run=MorningDigest(
                uow_factory=sales_uow,
                clock=clock,
                mailer=mailer,
                recipients=settings.digest_recipients,
                public_base_url=settings.public_base_url,
                shop_name=settings.shop_name,
                sender=settings.imprint.mail_footer(),
                messenger=_digest_messenger(settings),
            ).send_if_due,
        ),
        PeriodicJob(
            name="site.purge_pending_subscriptions",
            interval=PENDING_SUBSCRIPTION_SWEEP_INTERVAL,
            run=SubscriptionService(uow_factory=site_uow, clock=clock).purge_pending,
        ),
    ]
    if marketplace is not None:
        jobs += [
            PeriodicJob(
                name="marketplace.sync_listings",
                interval=EBAY_LISTING_SYNC_INTERVAL,
                run=marketplace.listings.sync_due,
            ),
            PeriodicJob(
                name="marketplace.fetch_orders",
                interval=EBAY_ORDER_FETCH_INTERVAL,
                run=marketplace.orders.fetch,
            ),
        ]

    dispatcher = OutboxDispatcher(
        engine=engine,
        listen_dsn=asyncpg_dsn(settings.database_url),
        events=event_registry,
        handlers=handlers,
        poll_seconds=settings.outbox_poll_seconds,
        max_attempts=settings.outbox_max_attempts,
    )
    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(dispatcher.run(stop))
            for job in jobs:
                group.create_task(run_periodically(job, stop))
    finally:
        if marketplace is not None:
            await marketplace.aclose()
        await payment_gateway.aclose()
        await carrier.aclose()
        await engine.dispose()


def _newsletter(
    settings: Settings,
    session_factory: async_sessionmaker[AsyncSession],
    clock: Clock,
    mailer: Mailer,
    handlers: HandlerRegistry,
) -> list[PeriodicJob]:
    """The newsletter (ADR 0049): its handlers, and the jobs that release the issues on
    the issue days (if there are new models) and forget unconfirmed requests."""
    start_newsletter_mappers()
    uow = newsletter_uow_factory(session_factory, public_base_url=settings.media_absolute_base_url)
    writer = IssueWriter(
        public_base_url=settings.public_base_url,
        shop_name=settings.shop_name,
        sender=settings.imprint.mail_footer(),
    )
    NewsletterHandlers(
        uow_factory=uow,
        mailer=mailer,
        clock=clock,
        public_base_url=settings.public_base_url,
        shop_name=settings.shop_name,
        sender=settings.imprint.mail_footer(),
        writer=writer,
    ).register(handlers)
    return [
        PeriodicJob(
            name="newsletter.purge_pending",
            interval=PENDING_SUBSCRIPTION_SWEEP_INTERVAL,
            run=NewsletterSubscriptionService(uow_factory=uow, clock=clock).purge_pending,
        ),
        PeriodicJob(
            name="newsletter.release_if_due",
            interval=NEWSLETTER_CHECK_INTERVAL,
            run=IssueService(
                uow_factory=uow,
                clock=clock,
                issue_days=settings.newsletter_issue_days,
                writer=writer,
            ).release_if_due,
        ),
    ]


def _digest_messenger(settings: Settings) -> Messenger | None:
    """WhatsApp group, Telegram and CallMeBot for the morning overview (ADR 0045, 0062)."""
    messengers: list[Messenger] = []
    if groups := settings.digest_whatsapp_groups:
        client = WahaClient(settings.waha_url, settings.waha_api_key.get_secret_value())
        messengers.append(WahaGroups(client, groups))
    if chats := settings.digest_telegram_chats:
        messengers.append(TelegramBot(settings.telegram_bot_token.get_secret_value(), chats))
    if phones := settings.digest_whatsapp_recipients:
        messengers.append(CallMeBotWhatsApp(phones))
    return Broadcast(messengers) if messengers else None


def _till_jobs(
    settings: Settings, uow_factory: UnitOfWorkFactory, clock: Clock
) -> list[PeriodicJob]:
    """The SumUp app's sales, fetched every minute (ADR 0041)."""
    if not settings.till_enabled:
        return []

    async def fetch() -> int:
        async with build_till(settings) as till:
            return await TillService(uow_factory=uow_factory, clock=clock, gateway=till).sync()

    return [PeriodicJob(name="inventory.fetch_till_sales", interval=TILL_FETCH_INTERVAL, run=fetch)]


def _automation(
    settings: Settings,
    session_factory: async_sessionmaker[AsyncSession],
    clock: Clock,
    handlers: HandlerRegistry,
) -> list[PeriodicJob]:
    """The workshop's automation (ADR 0034): plates for paid pieces, on events and hourly."""
    if not settings.autoplan:
        return []
    planner = AutoPlanner(uow_factory=manufacturing_uow_factory(session_factory), clock=clock)
    ManufacturingHandlers(planner=planner).register(handlers)
    return [
        PeriodicJob(
            name="manufacturing.plan_waiting",
            interval=AUTOPLAN_INTERVAL,
            run=planner.plan_waiting,
        )
    ]


async def _serve(settings: Settings) -> None:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(signum, _request_stop, stop, signum)
    await run_worker(settings, stop)


def _request_stop(stop: asyncio.Event, signum: int) -> None:
    _logger.info("worker.stopping", signal=signal.Signals(signum).name)
    stop.set()


def main() -> None:
    settings = Settings()
    configure_logging(environment=settings.environment, level=settings.log_level)
    asyncio.run(_serve(settings))


if __name__ == "__main__":
    main()
