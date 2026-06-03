from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import case, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ..auth import create_access_token, verify_password
from ..database import get_db
from ..deps import get_current_admin
from ..models import Admin, Exhibition, ExhibitionStatus, Photo, ProcessingStatus, SiteContent
from ..schemas import (
    AdminIdentity,
    ExhibitionCreate,
    ExhibitionUpdate,
    ExhibitionOrderUpdate,
    ExhibitionReorder,
    ExhibitionRead,
    ExhibitionStatusUpdate,
    LoginRequest,
    PhotoRead,
    PhotoStatusResponse,
    SiteContentItem,
    SiteContentRead,
    SiteContentUpdate,
    TokenResponse,
)
from ..services import (
    delete_photo_assets,
    process_photo_job,

    repair_exhibition_cover,
    serialize_exhibition,
)
from ..backup_service import create_backup, list_backups, restore_backup, get_backups_dir
from ..telegram import send_login_alert

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post("/auth/login", response_model=TokenResponse)
async def login(payload: LoginRequest, request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or request.headers.get("x-real-ip")
    if not ip:
        ip = request.client.host if request.client else "unknown"
    admin = db.query(Admin).filter(Admin.email == payload.email).first()
    
    if not admin or not admin.is_active or not verify_password(payload.password, admin.password_hash):
        background_tasks.add_task(send_login_alert, payload.email, False, ip)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        
    admin.last_login_at = datetime.now(UTC).replace(tzinfo=None)
    db.commit()
    
    background_tasks.add_task(send_login_alert, payload.email, True, ip)
    return TokenResponse(access_token=create_access_token(admin.email))


@router.get("/me", response_model=AdminIdentity)
def me(admin: Admin = Depends(get_current_admin)):
    return AdminIdentity(id=admin.id, email=admin.email)


@router.get("/exhibitions", response_model=list[ExhibitionRead])
def list_exhibitions(
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibitions = (
        db.query(Exhibition)
        .options(selectinload(Exhibition.photos))
        .order_by(Exhibition.sort_order.desc(), Exhibition.created_at.desc())
        .all()
    )
    return [serialize_exhibition(exhibition) for exhibition in exhibitions]


@router.post("/exhibitions", response_model=ExhibitionRead, status_code=status.HTTP_201_CREATED)
def create_exhibition(
    payload: ExhibitionCreate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    data = payload.model_dump()
    # sort_order가 명시되지 않았으면 현재 최대값 + 1로 자동 계산
    if not payload.model_fields_set or "sort_order" not in payload.model_fields_set:
        max_order = db.query(func.coalesce(func.max(Exhibition.sort_order), 0)).scalar()
        data["sort_order"] = max_order + 1
    exhibition = Exhibition(**data)
    db.add(exhibition)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Slug already exists") from exc
    db.refresh(exhibition)
    return serialize_exhibition(exhibition)


@router.get("/exhibitions/{exhibition_id}", response_model=ExhibitionRead)
def get_exhibition(
    exhibition_id: int,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibition = (
        db.query(Exhibition)
        .options(selectinload(Exhibition.photos))
        .filter(Exhibition.id == exhibition_id)
        .first()
    )
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")
    return serialize_exhibition(exhibition)


@router.patch("/exhibitions/reorder", response_model=list[ExhibitionRead])
def reorder_exhibitions(
    payload: ExhibitionReorder,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibitions = db.query(Exhibition).filter(Exhibition.id.in_(payload.exhibition_ids)).all()
    exhibition_map = {ex.id: ex for ex in exhibitions}

    current_orders = sorted([ex.sort_order for ex in exhibitions if ex.sort_order is not None], reverse=True)
    while len(current_orders) < len(exhibitions):
        current_orders.append(0)

    for idx, ex_id in enumerate(payload.exhibition_ids):
        if ex_id in exhibition_map:
            exhibition_map[ex_id].sort_order = current_orders[idx]

    db.commit()
    return [serialize_exhibition(exhibition_map[ex_id]) for ex_id in payload.exhibition_ids if ex_id in exhibition_map]

@router.patch("/exhibitions/{exhibition_id}", response_model=ExhibitionRead)
def update_exhibition(
    exhibition_id: int,
    payload: ExhibitionUpdate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibition = db.get(Exhibition, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")

    previous_status = exhibition.status
    # Only apply fields that were explicitly provided (not None)
    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(exhibition, field, value)
    if previous_status != exhibition.status and exhibition.status != ExhibitionStatus.HIDDEN and exhibition.published_at is None:
        exhibition.published_at = datetime.now(UTC).replace(tzinfo=None)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Slug already exists") from exc

    exhibition = (
        db.query(Exhibition)
        .options(selectinload(Exhibition.photos))
        .filter(Exhibition.id == exhibition_id)
        .first()
    )
    return serialize_exhibition(exhibition)


@router.patch("/exhibitions/{exhibition_id}/status", response_model=ExhibitionRead)
def update_exhibition_status(
    exhibition_id: int,
    payload: ExhibitionStatusUpdate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibition = db.get(Exhibition, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")
    previous_status = exhibition.status
    exhibition.status = payload.status
    if previous_status != payload.status and payload.status != "HIDDEN" and exhibition.published_at is None:
        exhibition.published_at = datetime.now(UTC).replace(tzinfo=None)
    db.commit()
    db.refresh(exhibition)
    return serialize_exhibition(exhibition)


@router.patch("/exhibitions/{exhibition_id}/order", response_model=ExhibitionRead)
def update_exhibition_order(
    exhibition_id: int,
    payload: ExhibitionOrderUpdate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibition = db.get(Exhibition, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")
    exhibition.sort_order = payload.sort_order
    db.commit()
    db.refresh(exhibition)
    return serialize_exhibition(exhibition)



@router.delete("/exhibitions/{exhibition_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_exhibition(
    exhibition_id: int,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibition = (
        db.query(Exhibition)
        .options(selectinload(Exhibition.photos))
        .filter(Exhibition.id == exhibition_id)
        .first()
    )
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")

    for photo in exhibition.photos:
        delete_photo_assets(photo)
    db.delete(exhibition)
    db.commit()


@router.post("/exhibitions/{exhibition_id}/photos", status_code=status.HTTP_202_ACCEPTED)
async def upload_photo(
    exhibition_id: int,
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibition = db.get(Exhibition, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")

    accepted: list[dict] = []
    for file in files:
        content = await file.read()
        photo = Photo(
            exhibition_id=exhibition_id,
            original_filename=file.filename or "upload.bin",
            storage_key=f"pending-{uuid4().hex}",
            processing_status=ProcessingStatus.PENDING,
        )
        db.add(photo)
        db.flush()
        accepted.append({"photo_id": photo.id, "processing_status": photo.processing_status})
        background_tasks.add_task(
            process_photo_job,
            photo.id,
            exhibition_id,
            photo.original_filename,
            content,
        )
    db.commit()
    if len(accepted) == 1:
        return accepted[0]
    return {"items": accepted}


@router.post("/photos", status_code=status.HTTP_202_ACCEPTED)
async def upload_photo_standalone(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Upload photos without associating them to an exhibition (gallery-only photos)."""
    accepted: list[dict] = []
    for file in files:
        content = await file.read()
        photo = Photo(
            exhibition_id=None,
            original_filename=file.filename or "upload.bin",
            storage_key=f"pending-{uuid4().hex}",
            processing_status=ProcessingStatus.PENDING,
        )
        db.add(photo)
        db.flush()
        accepted.append({"photo_id": photo.id, "processing_status": photo.processing_status})
        background_tasks.add_task(
            process_photo_job,
            photo.id,
            None,
            photo.original_filename,
            content,
        )
    db.commit()
    if len(accepted) == 1:
        return accepted[0]
    return {"items": accepted}


@router.get("/photos/unassigned", response_model=list[PhotoRead])
def list_unassigned_photos(
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Return all photos that are not assigned to any exhibition."""
    photos = (
        db.query(Photo)
        .filter(Photo.exhibition_id.is_(None))
        .order_by(Photo.created_at.desc())
        .all()
    )
    return photos


class _PhotoAssign(BaseModel):
    exhibition_id: int


@router.patch("/photos/{photo_id}/assign", response_model=PhotoStatusResponse)
def assign_photo_to_exhibition(
    photo_id: int,
    payload: _PhotoAssign,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Assign an unassigned photo to an exhibition."""
    photo = db.get(Photo, photo_id)
    if not photo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found")
    exhibition = db.get(Exhibition, payload.exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")
    photo.exhibition_id = payload.exhibition_id
    db.commit()
    db.refresh(photo)
    # Rebuild cover / clustering for the target exhibition
    exhibition = (
        db.query(Exhibition)
        .options(selectinload(Exhibition.photos))
        .filter(Exhibition.id == payload.exhibition_id)
        .first()
    )
    if exhibition:
        repair_exhibition_cover(exhibition)

    db.commit()
    return photo


@router.get("/photos/{photo_id}/status", response_model=PhotoStatusResponse)
def photo_status(
    photo_id: int,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    photo = db.get(Photo, photo_id)
    if not photo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found")
    return photo


@router.delete("/photos/{photo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_photo(
    photo_id: int,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    photo = db.get(Photo, photo_id)
    if not photo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found")

    exhibition_id = photo.exhibition_id
    delete_photo_assets(photo)
    db.delete(photo)
    db.flush()
    exhibition = (
        db.query(Exhibition)
        .options(selectinload(Exhibition.photos))
        .filter(Exhibition.id == exhibition_id)
        .first()
    )
    if exhibition:
        repair_exhibition_cover(exhibition)

    db.commit()


# ── Site Content ─────────────────────────────────────────────


@router.get("/content/public", response_model=SiteContentRead)
def get_content_public(db: Session = Depends(get_db)):
    """Public endpoint — no auth required — for visitor pages to load site copy."""
    rows = db.query(SiteContent).order_by(SiteContent.key).all()
    return SiteContentRead(items=[SiteContentItem(key=r.key, value_ko=r.value_ko, value_en=r.value_en) for r in rows])


@router.get("/content", response_model=SiteContentRead)
def get_content(
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    rows = db.query(SiteContent).order_by(SiteContent.key).all()
    return SiteContentRead(items=[SiteContentItem(key=r.key, value_ko=r.value_ko, value_en=r.value_en) for r in rows])


@router.patch("/content", response_model=SiteContentItem)
def update_content(
    payload: SiteContentUpdate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    row = db.query(SiteContent).filter(SiteContent.key == payload.key).first()
    if not row:
        raise HTTPException(status_code=404, detail="Content key not found")
    if payload.value_ko is not None:
        row.value_ko = payload.value_ko
    if payload.value_en is not None:
        row.value_en = payload.value_en
    db.commit()
    db.refresh(row)
    return SiteContentItem(key=row.key, value_ko=row.value_ko, value_en=row.value_en)

# ── Backups ─────────────────────────────────────────────


@router.get("/backups")
def get_backups(_: Admin = Depends(get_current_admin)):
    return {"items": list_backups()}


@router.post("/backups", status_code=status.HTTP_201_CREATED)
def trigger_backup(_: Admin = Depends(get_current_admin)):
    filename = create_backup()
    return {"filename": filename}


@router.post("/backups/{filename}/restore", status_code=status.HTTP_200_OK)
def trigger_restore(
    filename: str,
    _: Admin = Depends(get_current_admin),
):
    from ..backup_service import restore_backup
    restore_backup(filename)
    return {"message": "Restore successful"}


@router.delete("/backups/{filename}", status_code=status.HTTP_204_NO_CONTENT)
def delete_backup_endpoint(
    filename: str,
    _: Admin = Depends(get_current_admin),
):
    from ..backup_service import delete_backup
    delete_backup(filename)


@router.get("/backups/{filename}/download")
def download_backup(
    filename: str,
    _: Admin = Depends(get_current_admin),
):
    backup_path = get_backups_dir() / filename
    if not backup_path.exists() or not backup_path.is_file():
        raise HTTPException(status_code=404, detail="Backup archive not found")
    return FileResponse(path=backup_path, filename=filename, media_type="application/gzip")


@router.post("/system/reload-scheduler", status_code=status.HTTP_200_OK)
def reload_scheduler(request: Request, _: Admin = Depends(get_current_admin), db: Session = Depends(get_db)):
    from sqlalchemy import select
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
    
    from ..scheduler import send_weekly_report, auto_backup_job
    if hasattr(request.app.state, "scheduler"):
        scheduler = request.app.state.scheduler
        scheduler.add_job(send_weekly_report, 'cron', day_of_week=day, hour=hour, minute=0, id='weekly_report', replace_existing=True)
        if ab_enabled:
            scheduler.add_job(auto_backup_job, 'cron', day_of_week=ab_day, hour=ab_hour, minute=0, id='auto_backup', replace_existing=True)
        else:
            if scheduler.get_job('auto_backup'):
                scheduler.remove_job('auto_backup')
        return {"message": "Scheduler reloaded", "day": day, "hour": hour, "ab_enabled": ab_enabled}
    return {"message": "Scheduler not running"}

@router.post("/system/test-telegram", status_code=status.HTTP_200_OK)
async def test_telegram_notification(_: Admin = Depends(get_current_admin)):
    from ..telegram import send_telegram_message
    message = (
        "🔔 <b>Test Notification</b>\n\n"
        "이 메시지는 텔레그램 알림 설정이 정상적으로 작동하는지 확인하기 위한 테스트 메시지입니다.\n"
        "설정이 완벽하게 완료되었습니다! 🎉"
    )
    # Using 'login' type or None to bypass specific toggles, 
    # but passing None is best so it just sends regardless.
    await send_telegram_message(message, message_type=None)
    return {"message": "Test notification sent"}
