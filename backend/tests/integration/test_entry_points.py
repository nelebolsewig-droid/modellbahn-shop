"""The CLI and the worker process."""

import asyncio
import json
import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from modellbahn.cli import app as cli
from modellbahn.modules.identity.application.services import (
    IdentityService,
    StartedSession,
    UnitOfWorkFactory,
)
from modellbahn.modules.identity.domain.errors import InvalidCredentialsError, InvalidTokenError
from modellbahn.modules.identity.domain.model import LOCKOUT_THRESHOLD, AccountKind, StaffRole
from modellbahn.platform.config import Settings
from modellbahn.platform.mail import InMemoryMailer
from modellbahn.worker import run_worker
from tests.support import BACKEND_ROOT, eventually, token_from

PASSWORD = "Gleis 7 und Weiche 3"


@pytest.fixture
def cli_env(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MB_DATABASE_URL", settings.database_url)
    monkeypatch.setenv("MB_ENVIRONMENT", "test")
    monkeypatch.setenv("MB_ARGON2_TIME_COST", "1")
    monkeypatch.setenv("MB_ARGON2_MEMORY_COST", "8")
    monkeypatch.setenv("MB_ARGON2_PARALLELISM", "1")


def create_staff(*args: str, password: str = PASSWORD) -> tuple[int, str]:
    result = CliRunner().invoke(
        cli,
        ["create-staff", "--email", "chefin@example.com", "--name", "Chefin", *args],
        input=f"{password}\n",
    )
    return result.exit_code, result.output


@pytest.mark.usefixtures("cli_env")
class TestUnlockStaff:
    async def test_lifts_the_lock_of_a_staff_account(self, identity: IdentityService) -> None:
        await identity.create_staff(
            email="chefin@example.com",
            display_name="Chefin",
            role=StaffRole.OWNER,
            password=PASSWORD,
        )
        for _ in range(LOCKOUT_THRESHOLD):
            with pytest.raises(InvalidCredentialsError):
                await identity.login(
                    kind=AccountKind.STAFF,
                    email="chefin@example.com",
                    password="falsches Passwort",
                    user_agent=None,
                )

        result = await asyncio.to_thread(
            CliRunner().invoke, cli, ["unlock-staff", "--email", "chefin@example.com"]
        )
        assert result.exit_code == 0, result.output
        assert "Sperre aufgehoben: chefin@example.com" in result.output
        started = await identity.login(
            kind=AccountKind.STAFF, email="chefin@example.com", password=PASSWORD, user_agent=None
        )
        assert started.account.failed_login_count == 0

    async def test_an_unknown_address_fails(self) -> None:
        result = await asyncio.to_thread(
            CliRunner().invoke, cli, ["unlock-staff", "--email", "niemand@example.com"]
        )
        assert result.exit_code == 1
        assert "kein aktives Mitarbeiterkonto" in result.output


@pytest.mark.usefixtures("cli_env")
class TestStaffAccounts:
    async def test_lists_and_deletes_a_staff_account(self, identity: IdentityService) -> None:
        for email, role in (
            ("chefin@example.com", StaffRole.OWNER),
            ("ihre.echte@adresse.de", StaffRole.OWNER),
        ):
            await identity.create_staff(
                email=email, display_name="Inhaber", role=role, password=PASSWORD
            )

        listed = await asyncio.to_thread(CliRunner().invoke, cli, ["list-staff"])
        assert listed.exit_code == 0, listed.output
        assert listed.output.splitlines() == [
            "chefin@example.com  owner  ohne 2FA  Inhaber",
            "ihre.echte@adresse.de  owner  ohne 2FA  Inhaber",
        ]

        # Without --yes it asks first; "n" leaves the account as it is.
        kept = await asyncio.to_thread(
            CliRunner().invoke,
            cli,
            ["delete-staff", "--email", "ihre.echte@adresse.de"],
            input="n\n",
        )
        assert kept.exit_code == 1
        assert len(await identity.staff_members()) == 2

        deleted = await asyncio.to_thread(
            CliRunner().invoke,
            cli,
            ["delete-staff", "--email", "ihre.echte@adresse.de"],
            input="y\n",
        )
        assert deleted.exit_code == 0, deleted.output
        assert "Mitarbeiterkonto gelöscht: ihre.echte@adresse.de" in deleted.output
        assert [m.email for m in await identity.staff_members()] == ["chefin@example.com"]

    async def test_the_last_owner_and_unknown_addresses_are_refused(
        self, identity: IdentityService
    ) -> None:
        await identity.create_staff(
            email="chefin@example.com",
            display_name="Chefin",
            role=StaffRole.OWNER,
            password=PASSWORD,
        )
        last = await asyncio.to_thread(
            CliRunner().invoke, cli, ["delete-staff", "--email", "chefin@example.com", "--yes"]
        )
        assert last.exit_code == 1
        assert "das letzte Inhaberkonto" in last.output
        unknown = await asyncio.to_thread(
            CliRunner().invoke, cli, ["delete-staff", "--email", "niemand@example.com", "--yes"]
        )
        assert unknown.exit_code == 1
        assert "kein aktives Mitarbeiterkonto" in unknown.output


@pytest.mark.usefixtures("cli_env")
class TestCreateStaff:
    async def test_creates_an_account_that_can_log_in(
        self, identity: IdentityService, uow_factory: UnitOfWorkFactory
    ) -> None:
        exit_code, output = await asyncio.to_thread(
            create_staff, "--role", "owner", "--password-stdin"
        )
        assert exit_code == 0, output
        assert "Mitarbeiterkonto angelegt: chefin@example.com (owner)" in output

        started = await identity.login(
            kind=AccountKind.STAFF, email="chefin@example.com", password=PASSWORD, user_agent=None
        )
        assert started.account.role is StaffRole.OWNER

        exit_code, output = await asyncio.to_thread(
            create_staff, "--role", "staff", "--password-stdin"
        )
        assert exit_code == 1
        assert "Es gibt schon ein Mitarbeiterkonto" in output

    async def test_prompts_twice_without_password_stdin(self) -> None:
        runner = CliRunner()
        result = await asyncio.to_thread(
            runner.invoke,
            cli,
            ["create-staff", "--email", "lager@example.com", "--name", "Lager", "--role", "packer"],
            input=f"{PASSWORD}\n{PASSWORD}\n",
        )
        assert result.exit_code == 0, result.output
        assert "Passwort wiederholen" in result.output

    @pytest.mark.parametrize(
        ("args", "password", "message"),
        [
            (["--role", "owner", "--password-stdin"], "kurz", "mindestens 10 Zeichen"),
            (["--role", "owner", "--password-stdin"], "x" * 300, "höchstens 256 Zeichen"),
            (["--role", "owner", "--password-stdin"], "chefin@example.com", "nicht die E-Mail"),
            (["--role", "owner", "--password-stdin"], "", "kein Passwort"),
        ],
    )
    async def test_rejects_bad_passwords(
        self, args: list[str], password: str, message: str
    ) -> None:
        exit_code, output = await asyncio.to_thread(create_staff, *args, password=password)
        assert exit_code == 1
        assert message in output

    async def test_rejects_bad_input(self) -> None:
        runner = CliRunner()
        bad_email = await asyncio.to_thread(
            runner.invoke,
            cli,
            ["create-staff", "--email", "kein-mail", "--name", "X", "--role", "owner"],
        )
        assert bad_email.exit_code == 1
        assert "Keine gültige E-Mail-Adresse" in bad_email.output

        bad_name = await asyncio.to_thread(
            runner.invoke,
            cli,
            [
                "create-staff",
                "--email",
                "a@example.com",
                "--name",
                " ",
                "--role",
                "owner",
                "--password-stdin",
            ],
            input=f"{PASSWORD}\n",
        )
        assert bad_name.exit_code == 1
        assert "Der Name muss 1 bis 80 Zeichen haben" in bad_name.output

        bad_role = await asyncio.to_thread(
            runner.invoke,
            cli,
            ["create-staff", "--email", "a@example.com", "--name", "X", "--role", "boss"],
        )
        assert bad_role.exit_code == 2


@pytest.mark.usefixtures("cli_env")
class TestImportCatalog:
    async def test_imports_the_start_file_and_runs_again(self) -> None:
        runner = CliRunner()
        start = str(BACKEND_ROOT / "seed" / "startbestand.json")
        first = await asyncio.to_thread(runner.invoke, cli, ["import-catalog", start])
        assert first.exit_code == 0, first.output
        assert "Entwurf angelegt:   IFA ADK 70 Autokran" in first.output
        assert "Hinweis zu IFA ADK 70 Autokran: laut Shopify 2 Stück vorrätig" in first.output

        again = await asyncio.to_thread(runner.invoke, cli, ["import-catalog", start])
        assert again.exit_code == 0, again.output
        assert "0 Produkte und 0 Kategorien angelegt" in again.output

    async def test_a_wrong_file_fails(self, tmp_path: Path) -> None:
        runner = CliRunner()
        missing = await asyncio.to_thread(
            runner.invoke, cli, ["import-catalog", str(tmp_path / "fehlt.json")]
        )
        assert missing.exit_code == 1
        assert "Datei nicht gefunden" in missing.output

        unknown = tmp_path / "seed.json"
        unknown.write_text(
            json.dumps({"categories": [], "products": [{"name": "Kran", "category": "Kräne"}]}),
            encoding="utf-8",
        )
        result = await asyncio.to_thread(runner.invoke, cli, ["import-catalog", str(unknown)])
        assert result.exit_code == 1
        assert "Nichts eingespielt. Kran: unknown category 'Kräne'" in result.output


def test_export_openapi_writes_sorted_json(tmp_path: Path) -> None:
    target = tmp_path / "nested" / "openapi.json"
    result = CliRunner().invoke(cli, ["export-openapi", "--output", str(target)])
    assert result.exit_code == 0, result.output
    content = target.read_text(encoding="utf-8")
    assert content.endswith("}\n")
    document = json.loads(content)
    assert content == json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    assert document["info"]["title"] == "Modellbahn-Shop API"


async def test_worker_sends_the_verification_mail(
    settings: Settings, identity: IdentityService
) -> None:
    mailer = InMemoryMailer()
    stop = asyncio.Event()
    worker = asyncio.create_task(run_worker(settings, stop, mailer=mailer))
    try:
        await identity.register_customer(
            email="kunde@example.com", password=PASSWORD, display_name="Erika"
        )

        async def verified() -> StartedSession | None:
            # Other mails may leave too (the morning mail in shop hours): Erika's counts.
            sent = [mail for mail in mailer.sent if mail.to == "kunde@example.com"]
            if not sent:
                return None
            token = token_from(sent[0])
            try:
                return await identity.verify_email(token=token, password=PASSWORD, user_agent=None)
            except InvalidTokenError:
                return None  # the mail leaves before the worker commits its token

        started = await eventually(verified)
        assert started.account.email_verified
    finally:
        stop.set()
        async with asyncio.timeout(5):
            await worker


async def test_worker_process_stops_gracefully_on_sigterm(settings: Settings) -> None:
    env = {
        **os.environ,
        "MB_DATABASE_URL": settings.database_url,
        "MB_ENVIRONMENT": "production",
        "MB_PAYMENT_PROVIDER": "off",
        # Production refuses the development key of .env.example.
        "MB_S3_ACCESS_KEY_ID": "GK000000000000000000000001",
        # ... and starts only with an imprint.
        "MB_IMPRINT_COMPANY": "adp-Modelle",
        "MB_IMPRINT_OWNER": "Johann-Leon Diesterhaupt",
        "MB_IMPRINT_STREET": "Glambecker Straße 2",
        "MB_IMPRINT_POSTAL_CODE": "17235",
        "MB_IMPRINT_CITY": "Neustrelitz",
        "MB_IMPRINT_EMAIL": "info@adp-modelle.de",
        "MB_LOG_LEVEL": "INFO",
    }
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "modellbahn.worker",
        cwd=BACKEND_ROOT,
        env=env,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    assert process.stdout is not None
    try:
        async with asyncio.timeout(20):
            while True:
                line = await process.stdout.readline()
                # At end of output readline returns at once, so the timeout would never fire.
                assert line, "the worker exited before the dispatcher started"
                if b"outbox.dispatcher.started" in line:
                    break
        process.send_signal(signal.SIGTERM)
        async with asyncio.timeout(10):
            remaining = await process.stdout.read()
            exit_code = await process.wait()
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()

    assert exit_code == 0
    lines = [json.loads(line) for line in remaining.decode().splitlines() if line.startswith("{")]
    events = [line["event"] for line in lines]
    assert "worker.stopping" in events
    assert "outbox.dispatcher.stopped" in events


def test_the_worker_knows_every_event_type_of_the_api() -> None:
    # Separate interpreters: in this one the tests have imported every module already.
    def event_types(module: str) -> list[str]:
        script = (
            f"import {module}\n"
            "from modellbahn.platform.events import event_registry\n"
            "print('\\n'.join(event_registry.event_types()))\n"
        )
        result = subprocess.run(  # noqa: S603
            [sys.executable, "-c", script],
            cwd=BACKEND_ROOT,
            capture_output=True,
            text=True,
            check=True,
            env={**os.environ, "MB_LOG_LEVEL": "WARNING"},
        )
        return result.stdout.split()

    api = event_types("modellbahn.main")
    assert "catalog.product.published" in api
    assert event_types("modellbahn.worker") == api
