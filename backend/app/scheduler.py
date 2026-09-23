import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, UTC
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from .database import db_context
from .models import SiteContent, VisitorLog
from .telegram import alert_text, send_telegram_message

logger = logging.getLogger(__name__)


_VALID_CRON_DAYS = {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}


@dataclass(frozen=True)
class SchedulerConfig:
    weekly_report_day: str = "mon"
    weekly_report_hour: int = 9
    auto_backup_enabled: bool = False
    auto_backup_day: str = "sun"
    auto_backup_hour: int = 3


def _content_value(db: Session, key: str, default: str) -> str:
    row = db.execute(select(SiteContent).where(SiteContent.key == key)).scalar_one_or_none()
    return row.value_en if row and row.value_en else default


def _cron_day(db: Session, key: str, default: str) -> str:
    value = _content_value(db, key, default).lower()
    return value if value in _VALID_CRON_DAYS else default


def _cron_hour(db: Session, key: str, default: int) -> int:
    value = _content_value(db, key, str(default))
    try:
        hour = int(value)
    except ValueError:
        return default
    return hour if 0 <= hour <= 23 else default


def load_scheduler_config(db: Session) -> SchedulerConfig:
    return SchedulerConfig(
        weekly_report_day=_cron_day(db, "system.weekly_report_day", "mon"),
        weekly_report_hour=_cron_hour(db, "system.weekly_report_hour", 9),
        auto_backup_enabled=_content_value(db, "system.auto_backup", "false").lower() == "true",
        auto_backup_day=_cron_day(db, "system.auto_backup_day", "sun"),
        auto_backup_hour=_cron_hour(db, "system.auto_backup_hour", 3),
    )


def configure_scheduler(scheduler, config: SchedulerConfig) -> None:
    scheduler.add_job(
        send_weekly_report,
        "cron",
        day_of_week=config.weekly_report_day,
        hour=config.weekly_report_hour,
        minute=0,
        id="weekly_report",
        replace_existing=True,
    )
    if config.auto_backup_enabled:
        scheduler.add_job(
            auto_backup_job,
            "cron",
            day_of_week=config.auto_backup_day,
            hour=config.auto_backup_hour,
            minute=0,
            id="auto_backup",
            replace_existing=True,
        )
    elif scheduler.get_job("auto_backup"):
        scheduler.remove_job("auto_backup")

    scheduler.add_job(
        clean_old_visitor_logs,
        "cron",
        hour=4,
        minute=0,
        id="clean_visitor_logs",
        replace_existing=True,
    )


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
                VisitorLog.is_bot.is_(True),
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
        f"<b>Recorded Visits (sampled):</b> {total_visits}\n"
        f"<b>Unique Visitors (IPs):</b> {unique_ips}\n"
        f"<b>Human Visits:</b> {human_visits}\n"
        f"<b>Bot Visits:</b> {bot_visits}\n"
    )

    await send_telegram_message(report_message, "weekly")
    logger.info("Weekly traffic report sent.")

async def auto_backup_job() -> None:
    logger.info("Running automatic backup...")
    try:
        from .backup_service import create_backup
        import asyncio
        filename = await asyncio.to_thread(create_backup)
        logger.info(f"Automatic backup created: {filename}")
        await send_telegram_message(f"✅ <b>Auto Backup Successful</b>\n\nBackup file <code>{alert_text(filename)}</code> has been created successfully.")
    except Exception as e:
        logger.error(f"Error creating automatic backup: {e}")
        await send_telegram_message(f"❌ <b>Auto Backup Failed</b>\n\nAn error occurred during automatic backup:\n<code>{alert_text(str(e))}</code>")

async def clean_old_visitor_logs() -> None:
    logger.info("Cleaning up old visitor logs...")
    try:
        now = datetime.now(UTC).replace(tzinfo=None)
        cutoff = now - timedelta(days=30)
        with db_context() as db:
            from sqlalchemy import delete
            stmt = delete(VisitorLog).where(VisitorLog.created_at < cutoff)
            db.execute(stmt)
            db.commit()
    except Exception as e:
        logger.error(f"Error cleaning old logs: {e}")
