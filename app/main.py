"""FastAPI application factory and wiring."""

from fastapi import FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles

from app.core.templating import APP_DIR, templates
from app.features.items.routes import router as items_router
from app.features.items.service import ItemError, ItemNotFound
from app.features.review.routes import router as review_router


def _render_error(request: Request, message: str, status_code: int) -> Response:
    if request.headers.get("HX-Request"):
        # htmx will not swap a 4xx into the element that produced it, so a
        # rejection posted from a form would otherwise be silent. Retarget it at
        # the page-level banner, keeping the honest status code.
        return templates.TemplateResponse(
            request,
            "_flash.html",
            {"message": message},
            status_code=status_code,
            headers={"HX-Retarget": "#flash", "HX-Reswap": "innerHTML"},
        )
    return templates.TemplateResponse(
        request, "error.html", {"message": message}, status_code=status_code
    )


def create_app() -> FastAPI:
    app = FastAPI(title="tracky", docs_url="/docs", redoc_url=None)

    app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")

    app.include_router(items_router)
    app.include_router(review_router)

    # Domain rejections are rendered, not tracebacks. Starlette walks the MRO, so
    # the ItemNotFound handler wins over the ItemError one.
    @app.exception_handler(ItemNotFound)
    async def _item_not_found(request: Request, exc: ItemNotFound) -> Response:
        return _render_error(request, str(exc), 404)

    @app.exception_handler(ItemError)
    async def _item_rejected(request: Request, exc: ItemError) -> Response:
        return _render_error(request, str(exc), 400)

    @app.get("/health", include_in_schema=False)
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
