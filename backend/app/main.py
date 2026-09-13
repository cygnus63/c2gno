from __future__ import annotations

import asyncio
import logging
import re
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from starlette.background import BackgroundTask
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from .config import get_settings
from .database import db_context, init_db
from .limiter import get_client_ip, limiter
from .models import VisitorLog
from .routes.admin import router as admin_router
from .routes.public import render_exhibition_html, router as public_router
from .services import retry_incomplete_jobs, seed_admin, seed_content
from .storage import ensure_storage_layout
from .telegram import send_attack_alert, send_visitor_alert
from .scheduler import configure_scheduler, load_scheduler_config

settings = get_settings()
origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]

visitor_alert_cache: dict[str, float] = {}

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


app.include_router(admin_router)
app.include_router(public_router)
from .routes.cities import router as cities_router
app.include_router(cities_router)

BOT_REGEX = re.compile(r"(bot|crawler|spider|slurp|facebookexternalhit|whatsapp|google|bing|yandex|duckduckgo|lighthouse)", re.IGNORECASE)
ATTACK_PATH_REGEX = re.compile(r"(\.env|\.git|wp-admin|phpmyadmin|config\.php|\.sql|aws)", re.IGNORECASE)

async def log_visitor(ip: str, path: str, user_agent: str, is_bot: bool) -> None:
    with db_context() as db:
        log = VisitorLog(ip_address=ip, path=path, user_agent=user_agent, is_bot=is_bot)
        db.add(log)
        db.commit()


def append_background_task(response, task: BackgroundTask) -> None:
    existing_task = response.background
    if existing_task is None:
        response.background = task
        return

    async def run_tasks() -> None:
        await existing_task()
        await task()

    response.background = BackgroundTask(run_tasks)


def fire_and_forget(coro):
    async def wrapped():
        try:
            await coro
        except Exception as e:
            logging.error(f"Background task failed: {e}")
    asyncio.create_task(wrapped())


@app.middleware("http")
async def traffic_monitoring_middleware(request: Request, call_next):
    ip = get_client_ip(request)
    path = request.url.path
    user_agent = request.headers.get("user-agent", "")
    
    # Exclude static assets from logging to prevent DB bloat
    if path.startswith("/assets") or path.startswith("/media") or path.startswith("/favicon"):
        return await call_next(request)

    is_bot = bool(BOT_REGEX.search(user_agent))
    
    # Check for attack patterns
    if ATTACK_PATH_REGEX.search(path):
        fire_and_forget(send_attack_alert(ip, path, "Suspicious path access attempt"))

    now = time.time()
    last_alert = visitor_alert_cache.get(ip, 0)
    if now - last_alert > 300:
        visitor_alert_cache[ip] = now
        fire_and_forget(send_visitor_alert(ip, path, user_agent, is_bot))
        
        if len(visitor_alert_cache) > 1000:
            for cached_ip, timestamp in list(visitor_alert_cache.items()):
                if now - timestamp > 300:
                    visitor_alert_cache.pop(cached_ip, None)
            
            # Prevent infinite growth if too many requests within 300s
            if len(visitor_alert_cache) > 1000:
                visitor_alert_cache.clear()
        
    task = BackgroundTask(log_visitor, ip, path, user_agent, is_bot)
    response = await call_next(request)
    append_background_task(response, task)
    return response



@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/exhibitions/{slug}")
def exhibition_page(slug: str, request: Request):
    return render_exhibition_html(slug, request)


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
app.mount("/media/derived", StaticFiles(directory=derived_root), name="media")
