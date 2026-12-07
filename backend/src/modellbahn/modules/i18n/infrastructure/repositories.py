from collections.abc import Collection, Mapping, Sequence
from datetime import datetime
from functools import partial

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from modellbahn.modules.i18n.domain.model import Language, Translation, source_key
from modellbahn.modules.i18n.infrastructure.tables import translations
from modellbahn.platform.uow import UnitOfWork


class SqlTranslationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def texts(self, language: Language, keys: Collection[str]) -> Mapping[str, str]:
        rows = await self._session.execute(
            select(translations.c.source_key, translations.c.text).where(
                translations.c.language == language.value,
                translations.c.source_key.in_(list(keys)),
            )
        )
        return {row.source_key: row.text for row in rows}

    async def save(self, items: Sequence[Translation], *, now: datetime) -> None:
        if not items:
            return
        values = {
            (t.language.value, source_key(t.source)): {
                "language": t.language.value,
                "source_key": source_key(t.source),
                "source": t.source,
                "text": t.text,
                "updated_at": now,
            }
            for t in items
        }
        statement = insert(translations).values(list(values.values()))
        await self._session.execute(
            statement.on_conflict_do_update(
                index_elements=[translations.c.language, translations.c.source_key],
                set_={"text": statement.excluded.text, "updated_at": statement.excluded.updated_at},
            )
        )

    async def counts(self) -> Mapping[Language, int]:
        rows = await self._session.execute(
            select(translations.c.language, func.count().label("n")).group_by(
                translations.c.language
            )
        )
        return {Language(row.language): int(row.n) for row in rows}


class SqlTranslationUnitOfWork(UnitOfWork):
    translations: SqlTranslationRepository

    def _attach(self, session: AsyncSession) -> None:
        self.translations = SqlTranslationRepository(session)


def translation_uow_factory(
    session_factory: async_sessionmaker[AsyncSession],
) -> partial[SqlTranslationUnitOfWork]:
    return partial(SqlTranslationUnitOfWork, session_factory)
