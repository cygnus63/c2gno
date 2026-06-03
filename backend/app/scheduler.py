import logging
from datetime import datetime, timedelta, UTC
from sqlalchemy import select, func
from .database import db_context
from .models import VisitorLog
from .telegram import send_telegram_message

logger = logging.getLogger(__name__)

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
        from .backup_service import create_backup
        import asyncio
        loop = asyncio.get_event_loop()
        filename = await loop.run_in_executor(None, create_backup)
        logger.info(f"Automatic backup created: {filename}")
        
        from .telegram import send_telegram_message
        await send_telegram_message(f"✅ <b>Auto Backup Successful</b>\n\nBackup file <code>{filename}</code> has been created successfully.")
    except Exception as e:
        logger.error(f"Error creating automatic backup: {e}")
        from .telegram import send_telegram_message
        await send_telegram_message(f"❌ <b>Auto Backup Failed</b>\n\nAn error occurred during automatic backup:\n<code>{e}</code>")
