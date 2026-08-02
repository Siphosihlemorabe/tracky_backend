"""Weekly review routes."""

from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse

from app.core.deps import SessionDep, UserIdDep
from app.core.rules import MAX_ACTIVE_ITEMS, STALE_AFTER_DAYS
from app.core.templating import templates
from app.features.review import service

router = APIRouter(prefix="/review", tags=["review"])


@router.get("", response_class=HTMLResponse)
async def review_view(
    request: Request, session: SessionDep, user_id: UserIdDep
) -> Response:
    summary = await service.review_summary(session, user_id)
    return templates.TemplateResponse(
        request,
        "review/review.html",
        {
            "summary": summary,
            "max_active": MAX_ACTIVE_ITEMS,
            "stale_after_days": STALE_AFTER_DAYS,
        },
    )
