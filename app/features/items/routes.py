"""Item and Today routes. Thin: parse, call one service function, render."""

from typing import Annotated

from fastapi import APIRouter, Form, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse

from app.core.deps import SessionDep, UserIdDep
from app.core.rules import MAX_ACTIVE_ITEMS, STALE_AFTER_DAYS
from app.core.templating import templates
from app.features.items import service
from app.features.items.models import ItemStatus

router = APIRouter(tags=["items"])

SEE_OTHER = 303


def _after_write(request: Request, location: str) -> Response:
    """HTMX asks the page to refresh itself; a plain form gets a redirect. Either
    way the browser ends up on a freshly rendered page."""
    if request.headers.get("HX-Request"):
        return Response(status_code=204, headers={"HX-Refresh": "true"})
    return RedirectResponse(location, status_code=SEE_OTHER)


@router.get("/", response_class=HTMLResponse)
@router.get("/today", response_class=HTMLResponse)
async def today_view(
    request: Request, session: SessionDep, user_id: UserIdDep
) -> Response:
    entries = await service.today(session, user_id)
    return templates.TemplateResponse(
        request,
        "items/today.html",
        {
            "entries": entries,
            "max_active": MAX_ACTIVE_ITEMS,
            "stale_after_days": STALE_AFTER_DAYS,
        },
    )


@router.get("/items", response_class=HTMLResponse)
async def list_view(
    request: Request,
    session: SessionDep,
    user_id: UserIdDep,
    status: ItemStatus | None = None,
) -> Response:
    """`?status=` narrows the table. FastAPI validates it against ItemStatus, so
    an unknown value is a 422 rather than a silently empty list."""
    items = await service.list_items(
        session, user_id, statuses=[status] if status else None
    )
    return templates.TemplateResponse(
        request,
        "items/list.html",
        {
            "items": items,
            "statuses": [value.value for value in ItemStatus],
            "selected": status.value if status else None,
        },
    )


@router.post("/items")
async def create_item(
    request: Request,
    session: SessionDep,
    user_id: UserIdDep,
    name: Annotated[str, Form()],
    learning_goal: Annotated[str, Form()] = "",
    next_action: Annotated[str, Form()] = "",
) -> Response:
    await service.create_item(
        session,
        user_id,
        name=name,
        learning_goal=learning_goal,
        next_action=next_action,
    )
    return _after_write(request, "/items")


@router.get("/items/{item_id}", response_class=HTMLResponse)
async def detail_view(
    request: Request, session: SessionDep, user_id: UserIdDep, item_id: int
) -> Response:
    detail = await service.get_item_detail(session, user_id, item_id)
    return templates.TemplateResponse(
        request,
        "items/detail.html",
        {"detail": detail, "stale_after_days": STALE_AFTER_DAYS},
    )


@router.post("/items/{item_id}/next-action")
async def set_next_action(
    request: Request,
    session: SessionDep,
    user_id: UserIdDep,
    item_id: int,
    next_action: Annotated[str, Form()] = "",
) -> Response:
    await service.set_next_action(session, user_id, item_id, next_action)
    return _after_write(request, f"/items/{item_id}")


@router.post("/items/{item_id}/learning-goal")
async def set_learning_goal(
    request: Request,
    session: SessionDep,
    user_id: UserIdDep,
    item_id: int,
    learning_goal: Annotated[str, Form()] = "",
) -> Response:
    await service.set_learning_goal(session, user_id, item_id, learning_goal)
    return _after_write(request, f"/items/{item_id}")


@router.post("/items/{item_id}/status")
async def change_status(
    request: Request,
    session: SessionDep,
    user_id: UserIdDep,
    item_id: int,
    status: Annotated[ItemStatus, Form()],
) -> Response:
    await service.change_status(session, user_id, item_id, status)
    return _after_write(request, f"/items/{item_id}")
