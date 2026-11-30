"""The projects on /projekte: the shop reads them, the Stellwerk keeps them."""

from collections.abc import Sequence
from uuid import UUID

from modellbahn.modules.site.application.ports import UnitOfWorkFactory
from modellbahn.modules.site.domain.errors import ProjectNotFoundError
from modellbahn.modules.site.domain.projects import Project, ProjectDetails
from modellbahn.platform.clock import Clock


def most_advanced_first(projects: Sequence[Project]) -> list[Project]:
    """The order of the shop: the furthest stage first, then the oldest entry."""
    return sorted(projects, key=lambda p: (-p.stage.rank, p.created_at))


class ProjectService:
    def __init__(self, *, uow_factory: UnitOfWorkFactory, clock: Clock) -> None:
        self._uow = uow_factory
        self._clock = clock

    async def all(self) -> list[Project]:
        async with self._uow() as uow:
            return most_advanced_first(await uow.projects.all())

    async def create(self, details: ProjectDetails) -> Project:
        project = Project.create(details, now=self._clock.now())
        async with self._uow() as uow:
            await uow.projects.insert(project)
            await uow.commit()
        return project

    async def change(self, project_id: UUID, details: ProjectDetails) -> Project:
        async with self._uow() as uow:
            project = await uow.projects.get(project_id)
            if project is None:
                raise ProjectNotFoundError
            project = project.changed(details, now=self._clock.now())
            await uow.projects.replace(project)
            await uow.commit()
        return project

    async def delete(self, project_id: UUID) -> None:
        async with self._uow() as uow:
            if not await uow.projects.delete(project_id):
                raise ProjectNotFoundError
            await uow.commit()
