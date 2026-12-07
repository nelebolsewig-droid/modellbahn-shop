"""Look up and store translations."""

from collections.abc import Callable, Iterable, Mapping, Sequence

from modellbahn.modules.i18n.application.ports import TranslationUnitOfWork
from modellbahn.modules.i18n.domain.model import Language, Translation, source_key
from modellbahn.platform.clock import Clock


class TranslationService:
    def __init__(self, uow_factory: Callable[[], TranslationUnitOfWork], clock: Clock) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    async def lookup(self, language: Language, sources: Iterable[str]) -> dict[str, str]:
        """German text -> its translation, for those that have one."""
        by_key = {source_key(s): s for s in set(sources) if s.strip()}
        if not by_key:
            return {}
        async with self._uow_factory() as uow:
            texts = await uow.translations.texts(language, by_key.keys())
        return {by_key[key]: text for key, text in texts.items()}

    async def missing(self, language: Language, sources: Iterable[str]) -> list[str]:
        """The texts among ``sources`` without a translation yet, in their order."""
        unique = list(dict.fromkeys(s for s in sources if s.strip()))
        found = await self.lookup(language, unique)
        return [s for s in unique if s not in found]

    async def save(self, language: Language, pairs: Sequence[tuple[str, str]]) -> int:
        translations = [
            Translation(language=language, source=source, text=text.strip())
            for source, text in pairs
            if source.strip() and text.strip()
        ]
        async with self._uow_factory() as uow:
            await uow.translations.save(translations, now=self._clock.now())
            await uow.commit()
        return len(translations)

    async def counts(self) -> Mapping[Language, int]:
        async with self._uow_factory() as uow:
            return await uow.translations.counts()
