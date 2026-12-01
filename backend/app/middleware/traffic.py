"""Traffic monitoring: visitor logging, bot detection and Telegram alerts for every request."""

from __future__ import annotations

import asyncio
import re
import time

from fastapi import Request
from starlette.background import BackgroundTask

from ..core.database import db_context
from ..core.http import get_client_ip
from ..models import VisitorLog
from ..services.telegram import send_attack_alert, send_visitor_alert

visitor_alert_cache = {}

BOT_REGEX = re.compile(r"(bot|crawler|spider|slurp|facebookexternalhit|whatsapp|google|bing|yandex|duckduckgo|lighthouse)", re.IGNORECASE)
ATTACK_PATH_REGEX = re.compile(r"(\.env|\.git|wp-admin|phpmyadmin|config\.php|\.sql|aws)", re.IGNORECASE)

async def log_visitor(ip: str, path: str, user_agent: str, is_bot: bool):
    with db_context() as db:
        log = VisitorLog(ip_address=ip, path=path, user_agent=user_agent, is_bot=is_bot)
        db.add(log)
        db.commit()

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
        asyncio.create_task(send_attack_alert(ip, path, "Suspicious path access attempt"))
        
    global visitor_alert_cache
        
    now = time.time()
    last_alert = visitor_alert_cache.get(ip, 0)
    if now - last_alert > 300:
        visitor_alert_cache[ip] = now
        asyncio.create_task(send_visitor_alert(ip, path, user_agent, is_bot))
        
        if len(visitor_alert_cache) > 1000:
            visitor_alert_cache = {k: v for k, v in visitor_alert_cache.items() if now - v <= 300}
        
    task = BackgroundTask(log_visitor, ip, path, user_agent, is_bot)
    response = await call_next(request)
    response.background = task
    return response
