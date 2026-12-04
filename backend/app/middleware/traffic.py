"""Traffic monitoring: bot/attack detection, Telegram alerts and sampled visitor logging for every request.

Registered in main.py via app.middleware("http")(traffic_monitoring_middleware)."""

from __future__ import annotations

import asyncio
import logging
import re
import time

from fastapi import HTTPException, Request
from starlette.background import BackgroundTask

from .monitoring import LogBudget
from ..core.database import db_context
from ..core.limiter import get_client_ip
from ..models import VisitorLog
from ..services.telegram import send_attack_alert, send_visitor_alert


visitor_alert_cache: dict[str, float] = {}


attack_alert_cache: dict[str, float] = {}


notification_tasks: set[asyncio.Task] = set()


MAX_NOTIFICATION_TASKS = 5


visitor_log_budget = LogBudget()


BOT_REGEX = re.compile(r"(bot|crawler|spider|slurp|facebookexternalhit|whatsapp|google|bing|yandex|duckduckgo|lighthouse)", re.IGNORECASE)


ATTACK_PATH_REGEX = re.compile(r"(\.env|\.git|wp-admin|phpmyadmin|config\.php|\.sql|aws)", re.IGNORECASE)


async def log_visitor(ip: str, path: str, user_agent: str, is_bot: bool) -> None:
    try:
        with db_context() as db:
            log = VisitorLog(ip_address=ip, path=path, user_agent=user_agent, is_bot=is_bot)
            db.add(log)
    except HTTPException as exc:
        # Logging must not turn a maintenance response into a background error.
        if exc.status_code not in (409, 503):
            raise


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
    # No unbounded semaphore waiters: discard excess notifications immediately.
    if len(notification_tasks) >= MAX_NOTIFICATION_TASKS:
        coro.close()
        return

    async def wrapped():
        try:
            await coro
        except Exception as exc:
            logging.error("Background task failed: %s", exc)

    task = asyncio.create_task(wrapped())
    notification_tasks.add(task)
    task.add_done_callback(notification_tasks.discard)


async def traffic_monitoring_middleware(request: Request, call_next):
    path = request.url.path[:255]

    # Exclude static assets from logging to prevent DB bloat (checked first: these are
    # the most frequent requests, e.g. every gallery thumbnail under /media/derived).
    if request.url.path in ("/health", "/health/") or path.startswith(("/assets", "/media", "/favicon")):
        return await call_next(request)

    ip = get_client_ip(request)
    user_agent = request.headers.get("user-agent", "")[:255]
    is_bot = bool(BOT_REGEX.search(user_agent))
    now = time.time()

    # Check for attack patterns
    if ATTACK_PATH_REGEX.search(path):
        last_attack = attack_alert_cache.get(ip, 0)
        if now - last_attack > 300:
            attack_alert_cache[ip] = now
            fire_and_forget(send_attack_alert(ip, path, "Suspicious path access attempt"))

            if len(attack_alert_cache) > 1000:
                for cached_ip, timestamp in list(attack_alert_cache.items()):
                    if now - timestamp > 300:
                        attack_alert_cache.pop(cached_ip, None)
                if len(attack_alert_cache) > 1000:
                    attack_alert_cache.clear()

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

    response = await call_next(request)
    if response.status_code == 429 or not visitor_log_budget.admit(ip):
        return response

    task = BackgroundTask(log_visitor, ip, path, user_agent, is_bot)
    append_background_task(response, task)
    return response
