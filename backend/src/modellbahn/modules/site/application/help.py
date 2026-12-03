"""The help topics: the Stellwerk writes them, the shop shows the published ones."""

from collections.abc import Sequence
from uuid import UUID

from modellbahn.modules.media.contracts.images import ImageView
from modellbahn.modules.site.application.photos import check_photos, load_photos
from modellbahn.modules.site.application.ports import UnitOfWorkFactory
from modellbahn.modules.site.domain.errors import HelpTopicNotFoundError
from modellbahn.modules.site.domain.help import HelpTopic, HelpTopicDetails
from modellbahn.platform.clock import Clock


def oldest_first(topics: Sequence[HelpTopic]) -> list[HelpTopic]:
    return sorted(topics, key=lambda t: (t.created_at, t.id))


class HelpService:
    def __init__(self, *, uow_factory: UnitOfWorkFactory, clock: Clock) -> None:
        self._uow = uow_factory
        self._clock = clock

    # --- Shop -------------------------------------------------------------------------

    async def published(self) -> list[HelpTopic]:
        return [t for t in await self.all() if t.published]

    async def published_one(self, topic_id: UUID) -> HelpTopic:
        async with self._uow() as uow:
            topic = await uow.help_topics.get(topic_id)
        if topic is None or not topic.published:
            raise HelpTopicNotFoundError
        return topic

    # --- Stellwerk --------------------------------------------------------------------

    async def all(self) -> list[HelpTopic]:
        async with self._uow() as uow:
            return oldest_first(await uow.help_topics.all())

    async def create(self, details: HelpTopicDetails) -> HelpTopic:
        topic = HelpTopic.create(details, now=self._clock.now())
        async with self._uow() as uow:
            await check_photos(uow, topic.photo_ids)
            await uow.help_topics.insert(topic)
            await uow.commit()
        return topic

    async def change(self, topic_id: UUID, details: HelpTopicDetails) -> HelpTopic:
        async with self._uow() as uow:
            topic = await uow.help_topics.get(topic_id)
            if topic is None:
                raise HelpTopicNotFoundError
            topic = topic.changed(details, now=self._clock.now())
            await check_photos(uow, topic.photo_ids)
            await uow.help_topics.replace(topic)
            await uow.commit()
        return topic

    async def delete(self, topic_id: UUID) -> None:
        async with self._uow() as uow:
            if not await uow.help_topics.delete(topic_id):
                raise HelpTopicNotFoundError
            await uow.commit()

    async def images(self, topics: Sequence[HelpTopic]) -> dict[UUID, ImageView]:
        """The photos of ``topics``, by asset id, in any state."""
        async with self._uow() as uow:
            return await load_photos(uow, (i for t in topics for i in t.photo_ids))
