from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.deps import get_current_admin
from ...models import Admin
from ...services.scheduler import configure_scheduler, load_scheduler_config


router = APIRouter()


@router.post("/system/reload-scheduler", status_code=status.HTTP_200_OK)
def reload_scheduler(
    request: Request,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if hasattr(request.app.state, "scheduler"):
        config = load_scheduler_config(db)
        configure_scheduler(request.app.state.scheduler, config)
        return {
            "message": "Scheduler reloaded",
            "day": config.weekly_report_day,
            "hour": config.weekly_report_hour,
            "ab_enabled": config.auto_backup_enabled,
        }
    return {"message": "Scheduler not running"}


@router.post("/system/test-telegram", status_code=status.HTTP_200_OK)
async def test_telegram_notification(_: Admin = Depends(get_current_admin)):
    from ...services.telegram import send_telegram_message
    message = (
        "🔔 <b>Test Notification</b>\n\n"
        "이 메시지는 텔레그램 알림 설정이 정상적으로 작동하는지 확인하기 위한 테스트 메시지입니다.\n"
        "설정이 완벽하게 완료되었습니다! 🎉"
    )
    # Using 'login' type or None to bypass specific toggles, 
    # but passing None is best so it just sends regardless.
    await send_telegram_message(message, message_type=None)
    return {"message": "Test notification sent"}
