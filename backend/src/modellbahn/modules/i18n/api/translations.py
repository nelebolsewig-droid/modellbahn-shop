"""The weekly translation run reads and fills the translations (ADR 0056).

``/api/v1/webhooks/translations`` with ``Authorization: Bearer <MB_TRANSLATION_TOKEN>``,
like the printer bridge: a program, not a browser. Without a key set it answers 404.
"""

import secrets
from typing import Annotated, Final

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, ConfigDict, Field

from modellbahn.modules.i18n.application.service import TranslationService
from modellbahn.modules.i18n.domain.model import SOURCE_MAX_LENGTH, Language
from modellbahn.platform.config import Settings
from modellbahn.platform.errors import NotFoundError, UnauthorizedError
from modellbahn.platform.http import app_state

router = APIRouter(prefix="/webhooks/translations", tags=["webhooks"])

_ITEMS_MAX: Final = 2000


def _key(request: Request, authorization: Annotated[str, Header()] = "") -> None:
    expected = app_state(request, "settings", Settings).translation_token.get_secret_value()
    if not expected:
        raise NotFoundError
    scheme, _, given = authorization.partition(" ")
    if scheme.lower() != "bearer" or not secrets.compare_digest(
        given.strip().encode(), expected.encode()
    ):
        raise UnauthorizedError("The translation key is missing or wrong.")


def _service(request: Request) -> TranslationService:
    return app_state(request, "translation_service", TranslationService)


Service = Annotated[TranslationService, Depends(_service)]
Source = Annotated[str, Field(max_length=SOURCE_MAX_LENGTH)]


class MissingIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    language: Language
    sources: list[Source] = Field(max_length=_ITEMS_MAX)


class MissingOut(BaseModel):
    missing: list[str]


class TranslationIn(BaseModel):
    source: Source
    text: Source


class SaveIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    language: Language
    items: list[TranslationIn] = Field(max_length=_ITEMS_MAX)


class SaveOut(BaseModel):
    saved: int


class CountsOut(BaseModel):
    counts: dict[str, int]


@router.post("/missing", include_in_schema=False, dependencies=[Depends(_key)])
async def missing(body: MissingIn, service: Service) -> MissingOut:
    """Which of these German texts have no translation into the language yet."""
    return MissingOut(missing=await service.missing(body.language, body.sources))


@router.put("", include_in_schema=False, dependencies=[Depends(_key)])
async def save(body: SaveIn, service: Service) -> SaveOut:
    """Store translations (a new one for the same German text replaces the old)."""
    saved = await service.save(body.language, [(i.source, i.text) for i in body.items])
    return SaveOut(saved=saved)


@router.get("", include_in_schema=False, dependencies=[Depends(_key)])
async def counts(service: Service) -> CountsOut:
    return CountsOut(counts={k.value: v for k, v in (await service.counts()).items()})
