"""FastAPI application factory and wiring."""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.core.templating import APP_DIR
from app.features.items.routes import router as items_router
from app.features.review.routes import router as review_router


def create_app() -> FastAPI:
    app = FastAPI(title="tracky", docs_url="/docs", redoc_url=None)

    app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")

    app.include_router(items_router)
    app.include_router(review_router)

    @app.get("/health", include_in_schema=False)
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
