from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

import re
from fastapi import BackgroundTasks
from starlette.background import BackgroundTask
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from .config import get_settings
from .database import init_db, db_context
from .models import VisitorLog
from .routes.admin import router as admin_router
from .routes.public import render_exhibition_html, router as public_router
from .services import retry_incomplete_jobs, seed_admin, seed_content
from .storage import ensure_storage_layout
from .telegram import send_attack_alert, send_visitor_alert
from .scheduler import send_weekly_report, auto_backup_job
from sqlalchemy import select
from .models import SiteContent

settings = get_settings()

visitor_alert_cache = {}

@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.db_file_path.parent.mkdir(parents=True, exist_ok=True)
    settings.nas_photo_root.mkdir(parents=True, exist_ok=True)
    ensure_storage_layout()
    init_db()
    seed_admin()
    seed_content()
    retry_incomplete_jobs()
    
    # Start Weekly Report Scheduler
    app.state.scheduler = AsyncIOScheduler()
    
    with db_context() as db:
        day_row = db.execute(select(SiteContent).where(SiteContent.key == "system.weekly_report_day")).scalar_one_or_none()
        hour_row = db.execute(select(SiteContent).where(SiteContent.key == "system.weekly_report_hour")).scalar_one_or_none()
        day = day_row.value_en if day_row and day_row.value_en else "mon"
        hour = int(hour_row.value_en) if hour_row and hour_row.value_en and hour_row.value_en.isdigit() else 9
        
        ab_enabled_row = db.execute(select(SiteContent).where(SiteContent.key == "system.auto_backup")).scalar_one_or_none()
        ab_day_row = db.execute(select(SiteContent).where(SiteContent.key == "system.auto_backup_day")).scalar_one_or_none()
        ab_hour_row = db.execute(select(SiteContent).where(SiteContent.key == "system.auto_backup_hour")).scalar_one_or_none()
        
        ab_enabled = ab_enabled_row.value_en == "true" if ab_enabled_row else False
        ab_day = ab_day_row.value_en if ab_day_row and ab_day_row.value_en else "sun"
        ab_hour = int(ab_hour_row.value_en) if ab_hour_row and ab_hour_row.value_en and ab_hour_row.value_en.isdigit() else 3
        
    app.state.scheduler.add_job(send_weekly_report, 'cron', day_of_week=day, hour=hour, minute=0, id='weekly_report', replace_existing=True)
    if ab_enabled:
        app.state.scheduler.add_job(auto_backup_job, 'cron', day_of_week=ab_day, hour=ab_hour, minute=0, id='auto_backup', replace_existing=True)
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


app.include_router(admin_router)
app.include_router(public_router)

BOT_REGEX = re.compile(r"(bot|crawler|spider|slurp|facebookexternalhit|whatsapp|google|bing|yandex|duckduckgo|lighthouse)", re.IGNORECASE)
ATTACK_PATH_REGEX = re.compile(r"(\.env|\.git|wp-admin|phpmyadmin|config\.php|\.sql|aws)", re.IGNORECASE)

async def log_visitor(ip: str, path: str, user_agent: str, is_bot: bool):
    with db_context() as db:
        log = VisitorLog(ip_address=ip, path=path, user_agent=user_agent, is_bot=is_bot)
        db.add(log)
        db.commit()

@app.middleware("http")
async def traffic_monitoring_middleware(request: Request, call_next):
    ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or request.headers.get("x-real-ip")
    if not ip:
        ip = request.client.host if request.client else "unknown"
    path = request.url.path
    user_agent = request.headers.get("user-agent", "")
    
    # Exclude static assets from logging to prevent DB bloat
    if path.startswith("/assets") or path.startswith("/media") or path.startswith("/favicon"):
        return await call_next(request)

    is_bot = bool(BOT_REGEX.search(user_agent))
    
    # Check for attack patterns
    if ATTACK_PATH_REGEX.search(path):
        import asyncio
        asyncio.create_task(send_attack_alert(ip, path, "Suspicious path access attempt"))
        
    import time
    global visitor_alert_cache
        
    now = time.time()
    last_alert = visitor_alert_cache.get(ip, 0)
    if now - last_alert > 300:
        visitor_alert_cache[ip] = now
        import asyncio
        asyncio.create_task(send_visitor_alert(ip, path, user_agent, is_bot))
        
        if len(visitor_alert_cache) > 1000:
            visitor_alert_cache = {k: v for k, v in visitor_alert_cache.items() if now - v <= 300}
        
    task = BackgroundTask(log_visitor, ip, path, user_agent, is_bot)
    response = await call_next(request)
    response.background = task
    return response



@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/exhibitions/{slug}")
def exhibition_page(slug: str, request: Request):
    return render_exhibition_html(slug, request)


@app.exception_handler(Exception)
def unhandled_exception(_: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": str(exc)})


media_root = settings.nas_photo_root
media_root.mkdir(parents=True, exist_ok=True)
derived_root = media_root / "derived"
derived_root.mkdir(parents=True, exist_ok=True)
app.mount("/media/derived", StaticFiles(directory=derived_root), name="media")
