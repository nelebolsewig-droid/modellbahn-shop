from collections.abc import Collection, Mapping, Sequence
from datetime import datetime
from types import TracebackType
from typing import Protocol, Self

from modellbahn.modules.i18n.domain.model import Language, Translation


class TranslationRepository(Protocol):
    async def texts(self, language: Language, keys: Collection[str]) -> Mapping[str, str]:
        """The translations stored for these source keys (key -> text)."""
        ...

    async def save(self, translations: Sequence[Translation], *, now: datetime) -> None: ...

    async def counts(self) -> Mapping[Language, int]: ...


class TranslationUnitOfWork(Protocol):
    @property
    def translations(self) -> TranslationRepository: ...

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    async def commit(self) -> None: ...
