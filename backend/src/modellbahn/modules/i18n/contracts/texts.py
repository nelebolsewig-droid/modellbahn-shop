"""Translate a shop response: for other modules' API layers."""

from collections.abc import Callable, Iterator
from typing import Annotated, Any

from fastapi import Depends, Query, Request
from pydantic import BaseModel

from modellbahn.modules.i18n.application.service import TranslationService
from modellbahn.modules.i18n.domain.model import Language
from modellbahn.platform.http import app_state

__all__ = ["Language", "Localizer", "StoreLocalizer", "localize_fields"]


class Localizer:
    """Puts the stored translations into a response; German (or no language) leaves it."""

    def __init__(self, service: TranslationService, language: Language | None) -> None:
        self._service = service
        self.language = language

    async def __call__[T: BaseModel](self, model: T, fields: frozenset[str]) -> T:
        if self.language is None:
            return model
        found = await self._service.lookup(self.language, _strings(model, fields))
        if found:
            localize_fields(model, fields, lambda text: found.get(text, text))
        return model


def _children(value: Any) -> Iterator[Any]:
    if isinstance(value, BaseModel):
        for name in type(value).model_fields:
            yield name, getattr(value, name)
    elif isinstance(value, list):
        for item in value:
            yield None, item


def _strings(value: Any, fields: frozenset[str]) -> Iterator[str]:
    for name, child in _children(value):
        if isinstance(child, str):
            if name in fields:
                yield child
        elif isinstance(child, list) and child and all(isinstance(c, str) for c in child):
            if name in fields:
                yield from child
        else:
            yield from _strings(child, fields)


def localize_fields(value: Any, fields: frozenset[str], translate: Callable[[str], str]) -> None:
    """Replace, in place, the strings of the named fields anywhere in ``value``."""
    for name, child in _children(value):
        if isinstance(child, str):
            if name in fields:
                setattr(value, name, translate(child))
        elif isinstance(child, list) and child and all(isinstance(c, str) for c in child):
            if name in fields:
                setattr(value, name, [translate(c) for c in child])
        else:
            localize_fields(child, fields, translate)


def _localizer(
    request: Request,
    lang: Annotated[
        Language | None,
        Query(description="Show the shop's texts in this language where translated."),
    ] = None,
) -> Localizer:
    return Localizer(app_state(request, "translation_service", TranslationService), lang)


StoreLocalizer = Annotated[Localizer, Depends(_localizer)]
