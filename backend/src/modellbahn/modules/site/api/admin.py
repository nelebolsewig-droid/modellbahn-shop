"""The fairs in the Stellwerk: keep the dates, publish them, send the fair news."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from modellbahn.modules.site.api.deps import (
    FairEditor,
    FairServiceDep,
    ProjectEditor,
    ProjectServiceDep,
    SubscriptionServiceDep,
    VisitServiceDep,
    VisitViewer,
)
from modellbahn.modules.site.api.errors import STAFF_ACCESS
from modellbahn.modules.site.api.schemas import (
    AdminFairListOut,
    AdminFairOut,
    AnnouncementOut,
    FairImageIn,
    FairIn,
    ProjectIn,
    ProjectListOut,
    ProjectOut,
    SubscriptionCountsOut,
    VisitDayOut,
    VisitsOut,
)
from modellbahn.modules.site.application.visits import DAYS_MAX
from modellbahn.platform.errors import problems

router = APIRouter(prefix="/admin", tags=["admin-site"])


@router.get(
    "/fairs",
    operation_id="listAdminFairs",
    summary="Every fair, the latest first",
    responses=problems(STAFF_ACCESS, unsafe=False, validated=False),
)
async def list_fairs(_: FairEditor, service: FairServiceDep) -> AdminFairListOut:
    fairs = await service.all()
    images = await service.images(fairs)
    return AdminFairListOut(items=[AdminFairOut.from_fair(fair, images) for fair in fairs])


@router.post(
    "/fairs",
    status_code=status.HTTP_201_CREATED,
    operation_id="createFair",
    summary="Add a fair",
    responses=problems(STAFF_ACCESS),
)
async def create_fair(body: FairIn, _: FairEditor, service: FairServiceDep) -> AdminFairOut:
    fair = await service.create(body.details(), published=body.published)
    return AdminFairOut.from_fair(fair)


@router.put(
    "/fairs/{fair_id}",
    operation_id="updateFair",
    summary="Change a fair (all of its details)",
    responses=problems({**STAFF_ACCESS, 404: ["fair_not_found"]}),
)
async def update_fair(
    fair_id: UUID, body: FairIn, _: FairEditor, service: FairServiceDep
) -> AdminFairOut:
    fair = await service.change(fair_id, body.details(), published=body.published)
    return AdminFairOut.from_fair(fair, await service.images([fair]))


@router.put(
    "/fairs/{fair_id}/image",
    operation_id="setFairImage",
    summary="Show a photo with the fair (an uploaded image), or take it away",
    responses=problems({**STAFF_ACCESS, 404: ["fair_not_found", "fair_image_not_found"]}),
)
async def set_fair_image(
    fair_id: UUID, body: FairImageIn, _: FairEditor, service: FairServiceDep
) -> AdminFairOut:
    """Upload the photo via ``/admin/media/uploads`` first (``studio: false``: a booth
    photo stays as taken), then name it here. It shows once the worker has its sizes."""
    fair = await service.show_image(fair_id, body.asset_id)
    return AdminFairOut.from_fair(fair, await service.images([fair]))


@router.delete(
    "/fairs/{fair_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteFair",
    summary="Remove a fair",
    responses=problems({**STAFF_ACCESS, 404: ["fair_not_found"]}),
)
async def delete_fair(fair_id: UUID, _: FairEditor, service: FairServiceDep) -> Response:
    await service.delete(fair_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/fairs/{fair_id}/announcement",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="announceFair",
    summary="Mail the fair to every confirmed subscriber of the fair news (once)",
    responses=problems(
        {
            **STAFF_ACCESS,
            404: ["fair_not_found"],
            409: ["fair_not_published", "fair_past", "fair_already_announced"],
        }
    ),
)
async def announce_fair(fair_id: UUID, _: FairEditor, service: FairServiceDep) -> AnnouncementOut:
    announcement = await service.announce(fair_id)
    return AnnouncementOut(
        fair=AdminFairOut.from_fair(announcement.fair, await service.images([announcement.fair])),
        recipients=announcement.recipients,
    )


@router.get(
    "/fair-news",
    operation_id="getFairNewsCounts",
    summary="How many receive the fair news",
    responses=problems(STAFF_ACCESS, unsafe=False, validated=False),
)
async def fair_news_counts(_: FairEditor, service: SubscriptionServiceDep) -> SubscriptionCountsOut:
    counts = await service.counts()
    return SubscriptionCountsOut(confirmed=counts["confirmed"], pending=counts["pending"])


@router.get(
    "/visits",
    operation_id="listVisits",
    summary="Visitors and page views of the shop per day",
    responses=problems(STAFF_ACCESS, unsafe=False),
)
async def list_visits(
    _: VisitViewer,
    service: VisitServiceDep,
    days: Annotated[int, Query(ge=1, le=DAYS_MAX)] = 30,
) -> VisitsOut:
    rows = await service.last_days(days)
    return VisitsOut(
        days=[VisitDayOut(day=r.day, visitors=r.visitors, page_views=r.page_views) for r in rows]
    )


@router.get(
    "/projects",
    operation_id="listAdminProjects",
    summary="The projects on /projekte, the most advanced first",
    responses=problems(STAFF_ACCESS, unsafe=False, validated=False),
)
async def list_projects(_: ProjectEditor, service: ProjectServiceDep) -> ProjectListOut:
    return ProjectListOut(items=[ProjectOut.from_project(p) for p in await service.all()])


@router.post(
    "/projects",
    status_code=status.HTTP_201_CREATED,
    operation_id="createProject",
    summary="Add a project",
    responses=problems(STAFF_ACCESS),
)
async def create_project(
    body: ProjectIn, _: ProjectEditor, service: ProjectServiceDep
) -> ProjectOut:
    return ProjectOut.from_project(await service.create(body.details()))


@router.put(
    "/projects/{project_id}",
    operation_id="updateProject",
    summary="Change a project (all of its details)",
    responses=problems({**STAFF_ACCESS, 404: ["project_not_found"]}),
)
async def update_project(
    project_id: UUID, body: ProjectIn, _: ProjectEditor, service: ProjectServiceDep
) -> ProjectOut:
    return ProjectOut.from_project(await service.change(project_id, body.details()))


@router.delete(
    "/projects/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteProject",
    summary="Remove a project",
    responses=problems({**STAFF_ACCESS, 404: ["project_not_found"]}),
)
async def delete_project(
    project_id: UUID, _: ProjectEditor, service: ProjectServiceDep
) -> Response:
    await service.delete(project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
