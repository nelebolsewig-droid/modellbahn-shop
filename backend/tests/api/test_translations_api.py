"""Translations of the shop's texts (ADR 0056): the weekly run fills them, the shop shows them."""

from collections.abc import AsyncIterator
from typing import Final

import pytest
from asgi_lifespan import LifespanManager
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import SecretStr

from modellbahn.main import create_app
from modellbahn.modules.media.application.services import MediaService
from modellbahn.platform.config import Settings
from tests.api.helpers import SHOP, assert_problem
from tests.api.test_site_help import HELP

RUN: Final = "/api/v1/webhooks/translations"
KEY: Final = "wochenlauf-schluessel"
AUTH: Final = {"Authorization": f"Bearer {KEY}"}


@pytest.fixture
async def app(settings: Settings, media: MediaService) -> AsyncIterator[FastAPI]:
    app = create_app(settings.model_copy(update={"translation_token": SecretStr(KEY)}))
    app.state.media_service = media
    async with LifespanManager(app):
        yield app


async def test_the_shop_shows_a_help_topic_in_the_visitors_language(
    staff_client: AsyncClient, client: AsyncClient
) -> None:
    created = await staff_client.post(
        HELP,
        json={
            "title": "Kleben",
            "summary": "Mit Sekundenkleber",
            "text": "Wenig Kleber.",
            "published": True,
        },
    )
    topic = created.json()["id"]

    missing = await client.post(
        f"{RUN}/missing",
        json={
            "language": "en",
            "sources": ["Kleben", "Mit Sekundenkleber", "Wenig Kleber.", "Kleben"],
        },
        headers=AUTH,
    )
    assert missing.json() == {"missing": ["Kleben", "Mit Sekundenkleber", "Wenig Kleber."]}
    saved = await client.put(
        RUN,
        json={
            "language": "en",
            "items": [
                {"source": "Kleben", "text": "Gluing"},
                {"source": "Wenig Kleber.", "text": "Little glue."},
            ],
        },
        headers=AUTH,
    )
    assert saved.json() == {"saved": 2}

    english = (await client.get(f"{SHOP}/help-topics/{topic}", params={"lang": "en"})).json()
    # What has no translation yet stays German.
    assert (english["title"], english["summary"], english["text"]) == (
        "Gluing",
        "Mit Sekundenkleber",
        "Little glue.",
    )
    german = (await client.get(f"{SHOP}/help-topics/{topic}")).json()
    assert german["title"] == "Kleben"
    french = (await client.get(f"{SHOP}/help-topics", params={"lang": "fr"})).json()
    assert french["items"][0]["title"] == "Kleben"

    # A changed German text has no translation until the next run brings one.
    await staff_client.put(
        f"{HELP}/{topic}", json={"title": "Kleben mit Gefühl", "published": True}
    )
    changed = (await client.get(f"{SHOP}/help-topics/{topic}", params={"lang": "en"})).json()
    assert changed["title"] == "Kleben mit Gefühl"
    assert (await client.get(RUN, headers=AUTH)).json() == {"counts": {"en": 2}}


async def test_the_run_needs_its_key(client: AsyncClient) -> None:
    assert_problem(
        await client.post(f"{RUN}/missing", json={"language": "en", "sources": []}),
        401,
        "not_authenticated",
    )
    wrong = await client.put(
        RUN, json={"language": "en", "items": []}, headers={"Authorization": "Bearer falsch"}
    )
    assert_problem(wrong, 401, "not_authenticated")
    assert_problem(
        await client.get(SHOP + "/help-topics", params={"lang": "de"}), 422, "validation_failed"
    )
