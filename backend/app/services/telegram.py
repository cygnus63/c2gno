import logging
from html import escape
import httpx
from sqlalchemy import select
from ..core.database import db_context
from ..models import SiteContent
from ..core.config import get_settings

logger = logging.getLogger(__name__)

def alert_text(value: str) -> str:
    """Bound untrusted fields before escaping, keeping HTML entities intact."""
    return escape(value[:255] + ("…" if len(value) > 255 else ""))


def get_system_setting(db, key: str, default: str = "") -> str:
    row = db.execute(select(SiteContent).where(SiteContent.key == key)).scalar_one_or_none()
    return row.value_en if row else default

async def send_telegram_message(text: str, message_type: str | None = None) -> None:
    with db_context() as db:
        
        if message_type == "login" and get_system_setting(db, "system.alert_login", "true") != "true":
            return
        if message_type == "attack" and get_system_setting(db, "system.alert_attack", "true") != "true":
            return
        if message_type == "weekly" and get_system_setting(db, "system.alert_weekly", "true") != "true":
            return
        if message_type == "visitor" and get_system_setting(db, "system.alert_visitor", "false") != "true":
            return

    settings = get_settings()
    bot_token = settings.telegram_bot_token
    chat_id = settings.telegram_chat_id

    if not bot_token or not chat_id:
        logger.warning("Telegram bot token or chat ID is not set. Skipping notification.")
        return

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML"
    }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload, timeout=5.0)
            if response.status_code != 200:
                logger.error(f"Failed to send Telegram message: {response.text}")
    except Exception as e:
        logger.error(f"Exception while sending Telegram message: {e}")

async def send_attack_alert(ip: str, path: str, reason: str) -> None:
    message = (
        f"🚨 <b>Security Alert</b>\n\n"
        f"<b>IP:</b> {alert_text(ip)}\n"
        f"<b>Path:</b> {alert_text(path)}\n"
        f"<b>Reason:</b> {alert_text(reason)}\n"
    )
    await send_telegram_message(message, "attack")

async def send_login_alert(email: str, success: bool, ip: str) -> None:
    status = "✅ Success" if success else "❌ Failed"
    message = (
        f"🔐 <b>Admin Login Attempt</b>\n\n"
        f"<b>Email:</b> {alert_text(email)}\n"
        f"<b>Status:</b> {status}\n"
        f"<b>IP:</b> {alert_text(ip)}\n"
    )
    await send_telegram_message(message, "login")

from .ua_parser import parse_user_agent

async def send_visitor_alert(ip: str, path: str, user_agent: str, is_bot: bool) -> None:
    bot_status = "🤖 Bot" if is_bot else "👤 Human"
    parsed_ua = parse_user_agent(user_agent)
    message = (
        f"👀 <b>New Visitor Logged</b>\n\n"
        f"<b>IP:</b> {alert_text(ip)}\n"
        f"<b>Path:</b> {alert_text(path)}\n"
        f"<b>Type:</b> {bot_status}\n"
        f"<b>Agent:</b> {alert_text(parsed_ua)}\n"
    )
    await send_telegram_message(message, "visitor")
