"""The photos of projects and help topics: check them on saving, load them for showing."""

from collections.abc import Collection, Iterable
from uuid import UUID

from modellbahn.modules.media.contracts.images import ImageView
from modellbahn.modules.site.application.ports import SiteUnitOfWork
from modellbahn.modules.site.domain.errors import SitePhotoNotFoundError


async def check_photos(uow: SiteUnitOfWork, ids: Collection[UUID]) -> None:
    """Every photo must be an uploaded image."""
    if ids and len(await uow.images.load(ids)) != len(set(ids)):
        raise SitePhotoNotFoundError


async def load_photos(uow: SiteUnitOfWork, ids: Iterable[UUID]) -> dict[UUID, ImageView]:
    wanted = list(dict.fromkeys(ids))
    return await uow.images.load(wanted) if wanted else {}
