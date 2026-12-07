"""The shop's public face: fairs, their calendar, the fair news sign-up and the imprint."""

from typing import Final
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status

from modellbahn.modules.i18n.contracts.texts import StoreLocalizer
from modellbahn.modules.site.api.deps import (
    FairServiceDep,
    HelpServiceDep,
    ImprintDep,
    ProjectServiceDep,
    PublicBaseUrlDep,
    SubscriptionServiceDep,
    VisitServiceDep,
    limit_fair_news,
)
from modellbahn.modules.site.api.schemas import (
    FairCalendarOut,
    FairOut,
    HelpTopicListOut,
    HelpTopicOut,
    ImprintOut,
    ProjectListOut,
    ProjectOut,
    SubscriptionIn,
    TokenIn,
)
from modellbahn.modules.site.application.ical import calendar
from modellbahn.platform.errors import FieldError, ValidationFailedError, problems

router = APIRouter(prefix="/store", tags=["store-site"])

# The texts the staff write, shown in the visitor's language where translated (ADR 0056).
_PROJECT_TEXTS: Final = frozenset({"name", "note", "timing"})
_HELP_TEXTS: Final = frozenset({"title", "summary", "text"})
_FAIR_TEXTS: Final = frozenset({"hours", "note"})

FAIRS_CACHE_CONTROL: Final = "public, max-age=60"
IMPRINT_CACHE_CONTROL: Final = "public, max-age=300"
CALENDAR_MEDIA_TYPE: Final = "text/calendar; charset=utf-8"
_CALENDAR_CONTENT: Final = {"text/calendar": {"schema": {"type": "string"}}}


@router.get(
    "/projects",
    operation_id="listProjects",
    summary="What the workshop is building next, the most advanced first",
    responses=problems(unsafe=False),
)
async def list_projects(
    response: Response, service: ProjectServiceDep, localize: StoreLocalizer
) -> ProjectListOut:
    response.headers["Cache-Control"] = FAIRS_CACHE_CONTROL
    found = await service.all()
    images = await service.images(found)
    out = ProjectListOut(items=[ProjectOut.from_project(p, images) for p in found])
    return await localize(out, _PROJECT_TEXTS)


@router.get(
    "/help-topics",
    operation_id="listHelpTopics",
    summary="Help with building the kits, the oldest topic first",
    responses=problems(unsafe=False),
)
async def list_help_topics(
    response: Response, service: HelpServiceDep, localize: StoreLocalizer
) -> HelpTopicListOut:
    response.headers["Cache-Control"] = FAIRS_CACHE_CONTROL
    topics = await service.published()
    images = await service.images(topics)
    out = HelpTopicListOut(items=[HelpTopicOut.from_topic(t, images) for t in topics])
    return await localize(out, _HELP_TEXTS)


@router.get(
    "/help-topics/{topic_id}",
    operation_id="getHelpTopic",
    summary="One published help topic",
    responses=problems({404: ["help_topic_not_found"]}, unsafe=False),
)
async def get_help_topic(
    topic_id: UUID, response: Response, service: HelpServiceDep, localize: StoreLocalizer
) -> HelpTopicOut:
    response.headers["Cache-Control"] = FAIRS_CACHE_CONTROL
    topic = await service.published_one(topic_id)
    out = HelpTopicOut.from_topic(topic, await service.images([topic]))
    return await localize(out, _HELP_TEXTS)


@router.get(
    "/fairs",
    operation_id="listFairs",
    summary="The fairs to come and the last ones",
    responses=problems(unsafe=False),
)
async def list_fairs(
    response: Response, service: FairServiceDep, localize: StoreLocalizer
) -> FairCalendarOut:
    fairs = await service.calendar()
    images = await service.images([*fairs.upcoming, *fairs.past])
    response.headers["Cache-Control"] = FAIRS_CACHE_CONTROL
    out = FairCalendarOut(
        upcoming=[FairOut.from_fair(fair, images) for fair in fairs.upcoming],
        past=[FairOut.from_fair(fair, images) for fair in fairs.past],
    )
    return await localize(out, _FAIR_TEXTS)


@router.get(
    "/fairs/calendar.ics",
    operation_id="getFairCalendar",
    summary="All fairs as a calendar to subscribe to (iCalendar)",
    response_class=Response,
    responses={
        200: {"description": "The calendar.", "content": _CALENDAR_CONTENT},
        **problems(unsafe=False, validated=False),
    },
)
async def fair_calendar(
    service: FairServiceDep, imprint: ImprintDep, base_url: PublicBaseUrlDep
) -> Response:
    body = calendar(await service.feed(), shop_name=imprint.shop_name, base_url=base_url)
    return Response(
        body,
        media_type=CALENDAR_MEDIA_TYPE,
        headers={"Cache-Control": FAIRS_CACHE_CONTROL},
    )


@router.get(
    "/fairs/{fair_id}/calendar.ics",
    operation_id="getFairEvent",
    summary="One fair as a calendar entry (iCalendar)",
    response_class=Response,
    responses={
        200: {"description": "The calendar entry.", "content": _CALENDAR_CONTENT},
        **problems({404: ["fair_not_found"]}, unsafe=False),
    },
)
async def fair_event(
    fair_id: UUID, service: FairServiceDep, imprint: ImprintDep, base_url: PublicBaseUrlDep
) -> Response:
    fair = await service.published(fair_id)
    body = calendar([fair], shop_name=imprint.shop_name, base_url=base_url)
    return Response(
        body,
        media_type=CALENDAR_MEDIA_TYPE,
        headers={
            "Cache-Control": FAIRS_CACHE_CONTROL,
            "Content-Disposition": 'attachment; filename="messe.ics"',
        },
    )


@router.post(
    "/fair-news/subscriptions",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="subscribeFairNews",
    summary="Ask for the fair news by e-mail (double opt-in)",
    responses=problems(rate_limited=True),
    dependencies=[Depends(limit_fair_news)],
)
async def subscribe(body: SubscriptionIn, service: SubscriptionServiceDep) -> None:
    """Always 202: the mail with the confirmation link goes out unless the address is
    confirmed already, and the answer never tells which."""
    if not body.consent:
        raise ValidationFailedError(
            [FieldError(field="consent", code="required", message="consent is required")]
        )
    await service.subscribe(body.email)


@router.post(
    "/fair-news/confirmations",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="confirmFairNews",
    summary="Confirm the fair news with the link from the mail",
    responses=problems({400: ["fair_news_token_invalid"]}, rate_limited=True),
    dependencies=[Depends(limit_fair_news)],
)
async def confirm(body: TokenIn, service: SubscriptionServiceDep) -> None:
    await service.confirm(body.token)


@router.post(
    "/fair-news/unsubscriptions",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="unsubscribeFairNews",
    summary="Leave the fair news with the link from any of its mails",
    responses=problems(rate_limited=True),
    dependencies=[Depends(limit_fair_news)],
)
async def unsubscribe(body: TokenIn, service: SubscriptionServiceDep) -> None:
    await service.unsubscribe(body.token)


@router.post(
    "/visits",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="recordVisit",
    summary="Count a page view of the shop (no cookie, nothing kept about the visitor)",
    responses=problems(validated=False),
)
async def record_visit(request: Request, service: VisitServiceDep) -> None:
    """The shop sends this once per page. The visitor is hashed with a salt of the day
    and forgotten the day after (ADR 0043)."""
    await service.record(
        address=request.client.host if request.client else "",
        user_agent=request.headers.get("user-agent", ""),
    )


@router.get(
    "/imprint",
    operation_id="getImprint",
    summary="Who runs the shop (provider details, § 5 DDG)",
    responses=problems(unsafe=False, validated=False),
)
async def get_imprint(
    response: Response, imprint: ImprintDep, base_url: PublicBaseUrlDep
) -> ImprintOut:
    response.headers["Cache-Control"] = IMPRINT_CACHE_CONTROL
    return ImprintOut.from_imprint(imprint, site_url=base_url)
