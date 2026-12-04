"""Application entry point (uvicorn backend.app.main:app) — wiring only.

Where things live:
  routes/      HTTP endpoints        (admin/ = /api/admin/*, public.py = /api/public/*, cities.py,
                                      pages.py = /health + /exhibitions/{slug}, media.py = /media/derived/*)
  services/    domain logic          (photos, exhibitions, site_content, backup, scheduler, telegram, storage …)
  middleware/  request middleware    (traffic monitoring)
  core/        config, db, security, auth dependency, rate limiter, maintenance lease
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from .core.config import get_settings
from .core.database import db_context, init_db
from .core.limiter import limiter
from .middleware.traffic import notification_tasks, traffic_monitoring_middleware
from .routes.admin import router as admin_router
from .routes.cities import router as cities_router
from .routes.media import router as media_router
from .routes.pages import router as pages_router
from .routes.public import router as public_router
from .services.accounts import seed_admin
from .services.photos import retry_incomplete_jobs
from .services.scheduler import configure_scheduler, load_scheduler_config
from .services.site_content import seed_content
from .services.storage import ensure_storage_layout

settings = get_settings()
origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]

@asynccontextmanager
async def lifespan(current_app: FastAPI):
    settings.db_file_path.parent.mkdir(parents=True, exist_ok=True)
    settings.nas_photo_root.mkdir(parents=True, exist_ok=True)
    ensure_storage_layout()
    init_db()
    seed_admin()
    seed_content()
    retry_incomplete_jobs()

    current_app.state.scheduler = AsyncIOScheduler()
    with db_context() as db:
        scheduler_config = load_scheduler_config(db)
    configure_scheduler(current_app.state.scheduler, scheduler_config)
    current_app.state.scheduler.start()

    try:
        yield
    finally:
        current_app.state.scheduler.shutdown()
        pending = list(notification_tasks)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Registration order matters for path matching — keep: admin → public → cities → pages → media.
app.include_router(admin_router)
app.include_router(public_router)
app.include_router(cities_router)

app.middleware("http")(traffic_monitoring_middleware)

app.include_router(pages_router)


@app.exception_handler(Exception)
def unhandled_exception(_: Request, exc: Exception):
    logging.error(f"Unhandled exception: {exc}")
    if settings.environment == "development":
        return JSONResponse(status_code=500, content={"detail": str(exc)})
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


media_root = settings.nas_photo_root
media_root.mkdir(parents=True, exist_ok=True)
derived_root = media_root / "derived"
derived_root.mkdir(parents=True, exist_ok=True)

app.include_router(media_router)
