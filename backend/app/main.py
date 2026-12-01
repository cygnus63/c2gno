"""Application entry point (uvicorn backend.app.main:app) — wiring only.

Where things live:
  routes/      HTTP endpoints        (admin/ = /api/admin/*, public.py = /api/public/*, pages.py = /health, /exhibitions/{slug})
  services/    domain logic          (photos, exhibitions, site_content, backup, scheduler, telegram, storage …)
  middleware/  request middleware    (traffic monitoring)
  core/        config, db, security, auth dependency, HTTP helpers
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .core.config import get_settings
from .core.database import db_context, init_db
from .middleware.traffic import traffic_monitoring_middleware
from .routes.admin import router as admin_router
from .routes.pages import router as pages_router
from .routes.public import router as public_router
from .services.accounts import seed_admin
from .services.photos import retry_incomplete_jobs
from .services.scheduler import apply_schedule, load_schedule_config
from .services.site_content import seed_content
from .services.storage import ensure_storage_layout

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.db_file_path.parent.mkdir(parents=True, exist_ok=True)
    settings.nas_photo_root.mkdir(parents=True, exist_ok=True)
    ensure_storage_layout()
    init_db()
    seed_admin()
    seed_content()
    retry_incomplete_jobs()
    
    # Start Weekly Report / Auto Backup Scheduler
    app.state.scheduler = AsyncIOScheduler()
    
    with db_context() as db:
        schedule_config = load_schedule_config(db)
        
    apply_schedule(app.state.scheduler, schedule_config)
    app.state.scheduler.start()
    
    yield
    
    app.state.scheduler.shutdown()


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Registration order matters for path matching — keep: admin → public → pages.
app.include_router(admin_router)
app.include_router(public_router)
app.include_router(pages_router)

app.middleware("http")(traffic_monitoring_middleware)


@app.exception_handler(Exception)
def unhandled_exception(_: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": str(exc)})


media_root = settings.nas_photo_root
media_root.mkdir(parents=True, exist_ok=True)
derived_root = media_root / "derived"
derived_root.mkdir(parents=True, exist_ok=True)
app.mount("/media/derived", StaticFiles(directory=derived_root), name="media")
