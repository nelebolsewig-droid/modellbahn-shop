"""Application settings, read from ``MB_*`` environment variables."""

import base64
import binascii
import re
from email.utils import parseaddr
from enum import StrEnum
from pathlib import Path
from typing import Final, Literal, Self

from argon2 import DEFAULT_MEMORY_COST, DEFAULT_PARALLELISM, DEFAULT_TIME_COST
from pydantic import AnyHttpUrl, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from modellbahn.platform.bank import BankAccount, bic_is_valid, iban_is_valid, normalise_iban
from modellbahn.platform.imprint import Imprint
from modellbahn.platform.telegram import parse_chat_ids
from modellbahn.platform.waha import parse_group_ids
from modellbahn.platform.whatsapp import WhatsAppRecipient, parse_recipients

type LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

_EKP_DIGITS = 10
_PARTICIPATION_DIGITS = 2
# The textbook example account of .env.example: customers would pay a stranger.
_EXAMPLE_IBAN = "DE89370400440532013000"

_ASYNC_DRIVER_PREFIX = "postgresql+asyncpg://"
_DEFAULT_SHOP_NAME = "Modellbahn-Shop"
# German VAT identification number: DE and nine digits (§ 27a UStG).
_VAT_ID = re.compile(r"^DE[0-9]{9}$")
# The development key of .env.example, which init-storage imports into the local storage.
_DEVELOPMENT_S3_ACCESS_KEY_ID = "GKba9ff40c8a82b4ef09ebaf72"
_DEVELOPMENT_S3_SECRET_ACCESS_KEY = (
    "7f38e28c0803bd1400af0bea7463f260950bc644c40e3bdc2e19579fde50dbbf"  # noqa: S105
)
# Encrypts eBay's tokens in development; production needs its own key.
_DEVELOPMENT_EBAY_TOKEN_KEY = "ZqRBv3tHXq7d1MZFtLyLPIyxnzo-iEThHRxOPHsD_QY="  # noqa: S105
_FERNET_KEY_BYTES = 32
# eBay's rule for the verification token of the account deletion endpoint.
_VERIFICATION_TOKEN = re.compile(r"^[A-Za-z0-9_-]{32,80}$")
# The verification token of .env.example; production needs its own.
_DEVELOPMENT_EBAY_VERIFICATION_TOKEN = "stellwerk-dev-pruefung-0123456789abcdef"  # noqa: S105


class Environment(StrEnum):
    """Where the process runs; production enables the strict safety checks."""

    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class MarketplaceMode(StrEnum):
    """How the shop reaches eBay."""

    OFF = "off"
    TEST = "test"
    """The built-in test marketplace: eBay's flow without eBay, nothing leaves the server."""
    SANDBOX = "sandbox"
    PRODUCTION = "production"


class CarrierMode(StrEnum):
    """How the shop books shipping labels with DHL (ADR 0023)."""

    OFF = "off"
    """No labels from the shop: the staff book them elsewhere and type the number in."""
    TEST = "test"
    """Labels drawn by the shop itself, marked as test labels; nothing leaves the server."""
    SANDBOX = "sandbox"
    """DHL's sandbox with its public test user: real API, no real parcels."""
    PRODUCTION = "production"
    """DHL with the shop's business account: real labels, billed by DHL."""


class PaymentProvider(StrEnum):
    """Who takes the shop's payments (ADR 0019)."""

    MOCK = "mock"
    """The test payment: the customer chooses the outcome, nothing is charged."""
    SUMUP = "sumup"
    """SumUp Online: the customer pays on SumUp's page (card, Apple Pay, Google Pay)."""
    OFF = "off"
    """No provider: the shop takes no orders."""


_LAST_DAY_OF_MONTH: Final = 31


class Settings(BaseSettings):
    """All runtime configuration of the API, the worker and the CLI.

    Every field maps to an environment variable with the ``MB_`` prefix, e.g.
    ``database_url`` is read from ``MB_DATABASE_URL``. The defaults suit a local
    development setup; production must provide real values.
    """

    model_config = SettingsConfigDict(env_prefix="MB_", frozen=True, extra="ignore")

    # Left out of repr(): the URL contains the database password.
    database_url: str = Field(
        default="postgresql+asyncpg://modellbahn:modellbahn@localhost:5432/modellbahn",
        repr=False,
    )
    environment: Environment = Environment.DEVELOPMENT
    public_base_url: str = "http://localhost:3000"
    cookie_secure: bool = True

    smtp_host: str = "localhost"
    smtp_port: int = Field(default=1025, ge=1, le=65535)
    smtp_from: str = f"{_DEFAULT_SHOP_NAME} <noreply@modellbahn.local>"
    smtp_starttls: bool = False
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None

    argon2_time_cost: int = Field(default=DEFAULT_TIME_COST, ge=1)
    argon2_memory_cost: int = Field(default=DEFAULT_MEMORY_COST, ge=8)
    argon2_parallelism: int = Field(default=DEFAULT_PARALLELISM, ge=1)

    outbox_poll_seconds: float = Field(default=5.0, gt=0)
    outbox_max_attempts: int = Field(default=10, ge=1, le=32767)

    # Requests per client address to login, registration, verification and reset
    # routes within the window; 0 switches the limit off.
    auth_rate_limit: int = Field(default=30, ge=0)
    auth_rate_window_seconds: float = Field(default=600.0, gt=0)
    # The same for checkouts and payments together; 0 switches the limit off.
    checkout_rate_limit: int = Field(default=30, ge=0)
    checkout_rate_window_seconds: float = Field(default=600.0, gt=0)

    # Object storage (S3 API). The defaults reach the storage service of docker-compose.yml
    # from the host, with the development key of .env.example.
    s3_endpoint_url: str = "http://localhost:3900"
    # Where browsers send uploads; presigned URLs are signed for this host.
    s3_public_endpoint_url: str = "http://localhost:3900"
    s3_region: str = "garage"
    s3_access_key_id: str = _DEVELOPMENT_S3_ACCESS_KEY_ID
    s3_secret_access_key: SecretStr = SecretStr(_DEVELOPMENT_S3_SECRET_ACCESS_KEY)
    # Originals stay private; the rendered image sizes are public.
    media_private_bucket: str = "mb-media-private"
    media_public_bucket: str = "mb-media-public"
    # Prefix of public image URLs. Relative by default: Caddy serves /medien on the site.
    media_public_base_url: str = "/medien"
    # The photo studio's cut-out model (ISNet, ONNX); the backend image ships it here.
    # Without the file the worker renders photos as uploaded (ADR 0031).
    studio_model_path: Path = Path("/app/models/isnet-general-use.onnx")
    # The studio works one photo at a time and only with this much memory free on the
    # host (a cut-out takes about 750 MB on top of the worker), not before the worker
    # has run for a while, and with a short pause after each photo. 0 switches a rule off.
    studio_min_free_mb: int = Field(default=1000, ge=0)
    studio_warmup_seconds: float = Field(default=90.0, ge=0)
    studio_pause_seconds: float = Field(default=5.0, ge=0)
    # After this long waiting for memory a photo goes through anyway; the worker's
    # memory limit keeps a shortfall to the worker (ADR 0031).
    studio_max_wait_seconds: float = Field(default=1200.0, ge=0)

    # Paid pieces without stock get their print plates queued by themselves (ADR 0034).
    autoplan: bool = True
    printer_bridge_token: SecretStr = SecretStr("")
    """The printer bridge's key (ADR 0049); empty switches the bridge's endpoint off."""
    translation_token: SecretStr = SecretStr("")
    """The weekly translation run's key (ADR 0056); empty switches its endpoints off."""
    digest_emails: str = ""
    """More addresses for the morning mail, comma-separated, beside MB_IMPRINT_EMAIL."""
    digest_whatsapp: SecretStr = SecretStr("")
    """The morning overview by WhatsApp (ADR 0045): ``+49170…:CALLMEBOT-KEY``, comma-separated."""
    telegram_bot_token: SecretStr = SecretStr("")
    digest_telegram: str = ""
    """Telegram chat ids for the morning overview (ADR 0045), comma-separated."""
    waha_url: str = "http://whatsapp:3000"
    """Our WhatsApp container (ADR 0062), service ``whatsapp`` with profile whatsapp."""
    waha_api_key: SecretStr = SecretStr("")
    digest_whatsapp_group: str = ""
    """WhatsApp groups for the morning overview (ADR 0062): ``120363…@g.us``, comma-separated."""

    log_level: LogLevel = "INFO"

    # The provider details of the imprint and the e-mail footer (§ 5 DDG). Personal data
    # of the owner, so they live in the environment, never in the code.
    imprint_company: str = ""
    imprint_owner: str = ""
    imprint_street: str = ""
    imprint_postal_code: str = ""
    imprint_city: str = ""
    imprint_country: str = "Deutschland"
    imprint_phone: str = ""
    imprint_email: str = ""
    imprint_vat_id: str = ""
    # The tax number from the tax office, for the invoices while there is no VAT ID.
    imprint_tax_number: str = ""

    fair_news_rate_limit: int = Field(default=10, ge=0)
    fair_news_rate_window_seconds: float = Field(default=600.0, gt=0)

    # The newsletter for customer accounts (ADR 0049): days of the month an issue goes
    # out if there are new models ("1" = monthly, "1,15" = twice); empty sends none.
    newsletter_days: str = "1"

    # eBay (ADR 0014). Sandbox and production use the keys of eBay's developer account:
    # the app's client id and secret, and the RuName that names the shop's callback.
    ebay_mode: MarketplaceMode = MarketplaceMode.OFF
    ebay_client_id: str = ""
    ebay_client_secret: SecretStr = SecretStr("")
    ebay_ru_name: str = ""
    # Encrypts eBay's tokens in the database: a Fernet key (32 bytes, URL-safe Base64),
    # e.g. from `python -c "import secrets, base64; print(base64.urlsafe_b64encode(
    # secrets.token_bytes(32)).decode())"`.
    ebay_token_key: SecretStr = SecretStr(_DEVELOPMENT_EBAY_TOKEN_KEY)
    # Answers eBay's check of the account deletion endpoint (ADR 0015): the token entered
    # with the endpoint in the developer account, 32 to 80 letters, digits, "_" or "-".
    ebay_verification_token: SecretStr = SecretStr("")

    # Payments (ADR 0019). SumUp needs an API key of the merchant account (sup_sk_...)
    # and its merchant code (MC...); the API address only changes in tests.
    payment_provider: PaymentProvider = PaymentProvider.MOCK
    sumup_api_key: SecretStr = SecretStr("")
    sumup_merchant_code: str = ""
    sumup_api_url: str = "https://api.sumup.com"
    # The till (ADR 0041): with key and merchant code, the worker fetches the sales of the
    # SumUp app every minute and books their pieces out. Off with MB_SUMUP_TILL=false.
    sumup_till: bool = True

    # Shipping labels from DHL (ADR 0023). The API key comes from the app in DHL's developer
    # portal; user and password are a system user of the business customer portal, the EKP
    # its ten-digit customer number. The sandbox brings its own test user and EKP.
    dhl_mode: CarrierMode = CarrierMode.OFF
    dhl_api_key: SecretStr = SecretStr("")
    dhl_username: str = ""
    dhl_password: SecretStr = SecretStr("")
    dhl_ekp: str = ""
    # Participation numbers of the contract: the last two digits of each billing number.
    dhl_participation_national: str = "01"
    dhl_participation_international: str = "01"
    # DHL's thermal label of 103 x 150 mm, the nearest to the packing desk's 100 x 150 mm
    # (4 x 6 inch) rolls; ``cli dhl-check --sandbox --buchen`` measures what DHL sends.
    dhl_print_format: str = "910-300-400"
    dhl_default_weight_g: int = Field(default=1000, ge=10, le=31_500)
    # GoGreen Plus with every label: where the contract books it automatically, DHL refuses
    # shipments that do not ask for it ("wird automatisch GoGreen Plus hinzugebucht").
    dhl_gogreen_plus: bool = False
    dhl_api_url: str = ""
    # Return labels (ADR 0057): the receiver ID of "DHL Retoure" from the business customer
    # portal (Retoure > Empfänger), e.g. "deu". Empty: the contract has no returns yet, the
    # Stellwerk offers none. The app in the developer portal needs the Returns API too.
    dhl_return_receiver_id: str = ""
    dhl_returns_api_url: str = ""

    # Payment in advance by bank transfer (ADR 0022): offered next to the provider as soon
    # as account holder and IBAN are set. The shop's own account, so it lives here only.
    bank_account_holder: str = ""
    bank_iban: str = ""
    bank_bic: str = ""
    bank_name: str = ""

    @field_validator("database_url")
    @classmethod
    def _require_asyncpg_driver(cls, value: str) -> str:
        if not value.startswith(_ASYNC_DRIVER_PREFIX):
            msg = f"must start with {_ASYNC_DRIVER_PREFIX!r}"
            raise ValueError(msg)
        return value

    @field_validator("public_base_url")
    @classmethod
    def _normalise_public_base_url(cls, value: str) -> str:
        # Links in e-mails are built by appending a path, so keep no trailing slash.
        return str(AnyHttpUrl(value)).rstrip("/")

    @field_validator("s3_endpoint_url", "s3_public_endpoint_url")
    @classmethod
    def _normalise_endpoint(cls, value: str) -> str:
        return str(AnyHttpUrl(value)).rstrip("/")

    @field_validator("media_public_base_url")
    @classmethod
    def _strip_trailing_slash(cls, value: str) -> str:
        # Image URLs are built by appending "/" and the storage key.
        return value.rstrip("/")

    @field_validator("smtp_from")
    @classmethod
    def _require_sender_address(cls, value: str) -> str:
        if "@" not in parseaddr(value)[1]:
            msg = "must contain an e-mail address, e.g. 'Shop <noreply@example.com>'"
            raise ValueError(msg)
        return value

    @field_validator("imprint_vat_id")
    @classmethod
    def _check_vat_id(cls, value: str) -> str:
        cleaned = value.replace(" ", "").upper()
        if cleaned and not _VAT_ID.fullmatch(cleaned):
            msg = "must be DE followed by nine digits, e.g. DE123456789"
            raise ValueError(msg)
        return cleaned

    @field_validator("bank_iban")
    @classmethod
    def _check_iban(cls, value: str) -> str:
        iban = normalise_iban(value)
        if iban and not iban_is_valid(iban):
            msg = "is not a valid IBAN (format or check digits)"
            raise ValueError(msg)
        return iban

    @field_validator("bank_bic")
    @classmethod
    def _check_bic(cls, value: str) -> str:
        bic = "".join(value.split()).upper()
        if bic and not bic_is_valid(bic):
            msg = "must be a BIC of 8 or 11 characters, e.g. BYLADEM1001"
            raise ValueError(msg)
        return bic

    @field_validator("dhl_ekp")
    @classmethod
    def _check_ekp(cls, value: str) -> str:
        ekp = "".join(value.split())
        if ekp and not (ekp.isdigit() and len(ekp) == _EKP_DIGITS):
            msg = "must be the ten digits of the DHL customer number (EKP)"
            raise ValueError(msg)
        return ekp

    @field_validator("dhl_participation_national", "dhl_participation_international")
    @classmethod
    def _check_participation(cls, value: str) -> str:
        if not (value.isdigit() and len(value) == _PARTICIPATION_DIGITS):
            msg = "must be the two digits of the participation, e.g. 01"
            raise ValueError(msg)
        return value

    @field_validator("ebay_token_key")
    @classmethod
    def _check_token_key(cls, value: SecretStr) -> SecretStr:
        try:
            key = base64.urlsafe_b64decode(value.get_secret_value().encode())
        except (binascii.Error, ValueError):
            key = b""
        if len(key) != _FERNET_KEY_BYTES:
            msg = "must be 32 bytes in URL-safe Base64 (a Fernet key)"
            raise ValueError(msg)
        return value

    @field_validator("ebay_verification_token")
    @classmethod
    def _check_verification_token(cls, value: SecretStr) -> SecretStr:
        token = value.get_secret_value()
        if token and not _VERIFICATION_TOKEN.fullmatch(token):
            msg = "must be 32 to 80 characters: letters, digits, '_' or '-'"
            raise ValueError(msg)
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def _upper_case_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @model_validator(mode="after")
    def _require_ebay_keys(self) -> Self:
        if self.ebay_mode not in {MarketplaceMode.SANDBOX, MarketplaceMode.PRODUCTION}:
            return self
        verification_token = self.ebay_verification_token.get_secret_value()
        missing = [
            name
            for name, value in (
                ("MB_EBAY_CLIENT_ID", self.ebay_client_id),
                ("MB_EBAY_CLIENT_SECRET", self.ebay_client_secret.get_secret_value()),
                ("MB_EBAY_RU_NAME", self.ebay_ru_name),
                # eBay enables production keys only with the account deletion endpoint.
                *(
                    [("MB_EBAY_VERIFICATION_TOKEN", verification_token)]
                    if self.ebay_mode is MarketplaceMode.PRODUCTION
                    else []
                ),
            )
            if not value.strip()
        ]
        if missing:
            msg = f"MB_EBAY_MODE={self.ebay_mode} needs {', '.join(missing)}"
            raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def _require_sumup_keys(self) -> Self:
        if self.payment_provider is not PaymentProvider.SUMUP:
            return self
        missing = [
            name
            for name, value in (
                ("MB_SUMUP_API_KEY", self.sumup_api_key.get_secret_value()),
                ("MB_SUMUP_MERCHANT_CODE", self.sumup_merchant_code),
            )
            if not value.strip()
        ]
        if missing:
            msg = f"MB_PAYMENT_PROVIDER=sumup needs {', '.join(missing)}"
            raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def _require_dhl_keys(self) -> Self:
        if self.dhl_mode not in {CarrierMode.SANDBOX, CarrierMode.PRODUCTION}:
            return self
        required = [("MB_DHL_API_KEY", self.dhl_api_key.get_secret_value())]
        if self.dhl_mode is CarrierMode.PRODUCTION:
            required += [
                ("MB_DHL_USERNAME", self.dhl_username),
                ("MB_DHL_PASSWORD", self.dhl_password.get_secret_value()),
                ("MB_DHL_EKP", self.dhl_ekp),
            ]
        missing = [name for name, value in required if not value.strip()]
        if missing:
            msg = f"MB_DHL_MODE={self.dhl_mode} needs {', '.join(missing)}"
            raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def _require_account_holder(self) -> Self:
        if bool(self.bank_iban) != bool(self.bank_account_holder.strip()):
            msg = "payment in advance needs both MB_BANK_ACCOUNT_HOLDER and MB_BANK_IBAN"
            raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def _refuse_insecure_production(self) -> Self:
        if self.environment is not Environment.PRODUCTION:
            return self
        if not self.cookie_secure:
            msg = "MB_COOKIE_SECURE=false is not allowed in production"
            raise ValueError(msg)
        if self.s3_access_key_id == _DEVELOPMENT_S3_ACCESS_KEY_ID:
            msg = "the development storage key of .env.example is not allowed in production"
            raise ValueError(msg)
        if not self.imprint.is_complete:
            msg = "the shop needs its imprint in production: set the MB_IMPRINT_* variables"
            raise ValueError(msg)
        if self.ebay_mode in {MarketplaceMode.TEST, MarketplaceMode.SANDBOX}:
            # Test sales would land among the real orders and in the workshop's picking.
            msg = f"MB_EBAY_MODE={self.ebay_mode} is not allowed in production (off or production)"
            raise ValueError(msg)
        if (
            self.ebay_mode is not MarketplaceMode.OFF
            and self.ebay_token_key.get_secret_value() == _DEVELOPMENT_EBAY_TOKEN_KEY
        ):
            msg = "the development MB_EBAY_TOKEN_KEY is not allowed in production"
            raise ValueError(msg)
        if self.ebay_verification_token.get_secret_value() == _DEVELOPMENT_EBAY_VERIFICATION_TOKEN:
            msg = "the development MB_EBAY_VERIFICATION_TOKEN is not allowed in production"
            raise ValueError(msg)
        if self.dhl_mode in {CarrierMode.TEST, CarrierMode.SANDBOX}:
            # Test labels would go out on real parcels, and DHL would not carry them.
            msg = f"MB_DHL_MODE={self.dhl_mode} is not allowed in production (off or production)"
            raise ValueError(msg)
        if self.bank_iban == _EXAMPLE_IBAN:
            msg = "the example account of .env.example is not allowed in production (MB_BANK_IBAN)"
            raise ValueError(msg)
        if self.payment_provider is PaymentProvider.MOCK:
            # Orders would count as paid without any money.
            msg = "MB_PAYMENT_PROVIDER=mock is not allowed in production (sumup or off)"
            raise ValueError(msg)
        return self

    @property
    def is_production(self) -> bool:
        """True when running with ``MB_ENVIRONMENT=production``."""
        return self.environment is Environment.PRODUCTION

    @property
    def bank_account(self) -> BankAccount | None:
        """The account for payment in advance, or None if the shop does not offer it."""
        if not self.bank_iban:
            return None
        return BankAccount(
            holder=self.bank_account_holder.strip(),
            iban=self.bank_iban,
            bic=self.bank_bic,
            bank_name=self.bank_name.strip(),
        )

    @property
    def till_enabled(self) -> bool:
        """Whether the worker fetches the SumUp app's sales (ADR 0041)."""
        return (
            self.sumup_till
            and bool(self.sumup_api_key.get_secret_value())
            and bool(self.sumup_merchant_code)
        )

    @property
    def shop_name(self) -> str:
        """Display name of the shop, taken from the sender of outgoing e-mails."""
        return parseaddr(self.smtp_from)[0] or _DEFAULT_SHOP_NAME

    @property
    def media_absolute_base_url(self) -> str:
        """Where the photos are, with the host: mails cannot use a path of the shop."""
        if self.media_public_base_url.startswith("/"):
            return f"{self.public_base_url}{self.media_public_base_url}"
        return self.media_public_base_url

    @property
    def newsletter_issue_days(self) -> tuple[int, ...]:
        """MB_NEWSLETTER_DAYS as days of the month (1 to 31); anything else is ignored."""
        days = {int(part) for part in self.newsletter_days.split(",") if part.strip().isdigit()}
        return tuple(sorted(day for day in days if 1 <= day <= _LAST_DAY_OF_MONTH))

    @property
    def digest_recipients(self) -> tuple[str, ...]:
        """Who gets the morning mail: the shop's address first, then MB_DIGEST_EMAILS."""
        found: dict[str, str] = {}
        for address in (self.imprint_email, *self.digest_emails.split(",")):
            if address := address.strip():
                found.setdefault(address.lower(), address)
        return tuple(found.values())

    @property
    def digest_whatsapp_recipients(self) -> tuple[WhatsAppRecipient, ...]:
        """Who gets the morning overview by WhatsApp, from MB_DIGEST_WHATSAPP."""
        return parse_recipients(self.digest_whatsapp.get_secret_value())

    @property
    def digest_whatsapp_groups(self) -> tuple[str, ...]:
        """Groups for the morning overview; none without the WhatsApp container's key."""
        if not self.waha_api_key.get_secret_value():
            return ()
        return parse_group_ids(self.digest_whatsapp_group)

    @property
    def digest_telegram_chats(self) -> tuple[str, ...]:
        """Chats for the morning overview; none without a bot token."""
        if not self.telegram_bot_token.get_secret_value():
            return ()
        return parse_chat_ids(self.digest_telegram)

    @property
    def imprint(self) -> Imprint:
        """The provider details as the imprint, the API and the e-mails show them."""
        return Imprint(
            shop_name=self.shop_name,
            company=self.imprint_company.strip(),
            owner=self.imprint_owner.strip(),
            street=self.imprint_street.strip(),
            postal_code=self.imprint_postal_code.strip(),
            city=self.imprint_city.strip(),
            country=self.imprint_country.strip(),
            phone=self.imprint_phone.strip(),
            email=self.imprint_email.strip(),
            vat_id=self.imprint_vat_id,
            tax_number=" ".join(self.imprint_tax_number.split()),
        )
