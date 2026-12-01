import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, UTC

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from ..core.database import db_context
from ..models import VisitorLog
from .backup import create_backup
from .site_content import get_content_row
from .telegram import send_telegram_message

logger = logging.getLogger(__name__)


# ── Schedule configuration (stored in SiteContent "system.*" keys) ──────────


@dataclass
class ScheduleConfig:
    day: str
    hour: int
    ab_enabled: bool
    ab_day: str
    ab_hour: int


def load_schedule_config(db: Session) -> ScheduleConfig:
    day_row = get_content_row(db, "system.weekly_report_day")
    hour_row = get_content_row(db, "system.weekly_report_hour")
    day = day_row.value_en if day_row and day_row.value_en else "mon"
    hour = int(hour_row.value_en) if hour_row and hour_row.value_en and hour_row.value_en.isdigit() else 9

    ab_enabled_row = get_content_row(db, "system.auto_backup")
    ab_day_row = get_content_row(db, "system.auto_backup_day")
    ab_hour_row = get_content_row(db, "system.auto_backup_hour")

    ab_enabled = ab_enabled_row.value_en == "true" if ab_enabled_row else False
    ab_day = ab_day_row.value_en if ab_day_row and ab_day_row.value_en else "sun"
    ab_hour = int(ab_hour_row.value_en) if ab_hour_row and ab_hour_row.value_en and ab_hour_row.value_en.isdigit() else 3

    return ScheduleConfig(day=day, hour=hour, ab_enabled=ab_enabled, ab_day=ab_day, ab_hour=ab_hour)


def apply_schedule(scheduler, config: ScheduleConfig) -> None:
    """(Re)register cron jobs. Idempotent: jobs are replaced by id; auto backup is removed when disabled."""
    scheduler.add_job(send_weekly_report, 'cron', day_of_week=config.day, hour=config.hour, minute=0, id='weekly_report', replace_existing=True)
    if config.ab_enabled:
        scheduler.add_job(auto_backup_job, 'cron', day_of_week=config.ab_day, hour=config.ab_hour, minute=0, id='auto_backup', replace_existing=True)
    else:
        if scheduler.get_job('auto_backup'):
            scheduler.remove_job('auto_backup')


# ── Jobs ─────────────────────────────────────────────────────────────────────


async def send_weekly_report() -> None:
    logger.info("Generating weekly traffic report...")
    now = datetime.now(UTC).replace(tzinfo=None)
    one_week_ago = now - timedelta(days=7)

    total_visits = 0
    bot_visits = 0
    unique_ips = 0

    try:
        with db_context() as db:
            # Query total visits in the last week
            total_visits_query = select(func.count(VisitorLog.id)).where(VisitorLog.created_at >= one_week_ago)
            total_visits = db.execute(total_visits_query).scalar() or 0

            # Query bot visits in the last week
            bot_visits_query = select(func.count(VisitorLog.id)).where(
                VisitorLog.created_at >= one_week_ago,
                VisitorLog.is_bot == True
            )
            bot_visits = db.execute(bot_visits_query).scalar() or 0

            # Query unique IPs
            unique_ips_query = select(func.count(func.distinct(VisitorLog.ip_address))).where(
                VisitorLog.created_at >= one_week_ago
            )
            unique_ips = db.execute(unique_ips_query).scalar() or 0

    except Exception as e:
        logger.error(f"Error querying weekly report data: {e}")
        return

    human_visits = total_visits - bot_visits

    report_message = (
        f"📊 <b>Weekly Traffic Report</b>\n"
        f"<i>{one_week_ago.strftime('%Y-%m-%d')} to {now.strftime('%Y-%m-%d')}</i>\n\n"
        f"<b>Total Visits:</b> {total_visits}\n"
        f"<b>Unique Visitors (IPs):</b> {unique_ips}\n"
        f"<b>Human Visits:</b> {human_visits}\n"
        f"<b>Bot Visits:</b> {bot_visits}\n"
    )

    await send_telegram_message(report_message)
    logger.info("Weekly traffic report sent.")

async def auto_backup_job() -> None:
    logger.info("Running automatic backup...")
    try:
        loop = asyncio.get_event_loop()
        filename = await loop.run_in_executor(None, create_backup)
        logger.info(f"Automatic backup created: {filename}")
        
        await send_telegram_message(f"✅ <b>Auto Backup Successful</b>\n\nBackup file <code>{filename}</code> has been created successfully.")
    except Exception as e:
        logger.error(f"Error creating automatic backup: {e}")
        await send_telegram_message(f"❌ <b>Auto Backup Failed</b>\n\nAn error occurred during automatic backup:\n<code>{e}</code>")
