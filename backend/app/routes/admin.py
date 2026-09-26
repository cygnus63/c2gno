from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ..auth import create_access_token, verify_password, decode_access_token, token_hash
from ..backup_service import create_backup, delete_backup, get_backups_dir, list_backups, restore_backup, get_backup_status
from ..config import get_settings
from ..database import db_context, get_db
from ..deps import get_current_admin, request_token
from ..limiter import get_client_ip, limiter
from ..models import Admin, Exhibition, ExhibitionLocation, ExhibitionStatus, Photo, ProcessingStatus, RevokedToken, SiteContent
from ..schemas import (
    AdminIdentity,
    ExhibitionCreate,
    ExhibitionOrderUpdate,
    ExhibitionReorder,
    ExhibitionRead,
    ExhibitionStatusUpdate,
    ExhibitionUpdate,
    LoginRequest,
    PhotoRead,
    PhotoStatusResponse,
    SiteContentItem,
    SiteContentRead,
    SiteContentUpdate,
    SystemSettingsUpdate,
    TokenResponse,
)
from ..services import (
    delete_photo_assets,
    process_photo_job,
    repair_exhibition_cover,
    serialize_photo,
    serialize_exhibition,
    get_korean_city_name,
)
from ..scheduler import configure_scheduler, load_scheduler_config
from ..telegram import send_login_alert

router = APIRouter(prefix="/api/admin", tags=["admin"])

ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png"}


def _cookie_secure() -> bool:
    return get_settings().environment != "development"


def _image_extension(filename: str | None) -> str:
    if not filename or "." not in filename:
        return ""
    return filename.rsplit(".", 1)[-1].lower()


def _validate_image_uploads(files: list[UploadFile]) -> None:
    for file in files:
        ext = _image_extension(file.filename)
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            label = ext or "unknown"
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unsupported file type: {label}")
        if file.size is not None and file.size > 20 * 1024 * 1024:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File size exceeds 20MB")


async def _queue_photo_uploads(
    *,
    files: list[UploadFile],
    exhibition_id: int | None,
    background_tasks: BackgroundTasks,
    db: Session,
) -> dict:
    _validate_image_uploads(files)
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


def _content_response(rows: list[SiteContent]) -> SiteContentRead:
    return SiteContentRead(
        items=[
            SiteContentItem(key=row.key, value_ko=row.value_ko, value_en=row.value_en)
            for row in rows
        ]
    )


@router.post("/auth/login", response_model=TokenResponse)
@limiter.limit("5/minute")
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    admin = db.query(Admin).filter(Admin.email == payload.email).first()

    if not admin or not admin.is_active or not verify_password(payload.password, admin.password_hash):
        background_tasks.add_task(send_login_alert, payload.email, False, ip)
        return JSONResponse(status_code=status.HTTP_401_UNAUTHORIZED, content={"detail": "Invalid credentials"}, background=background_tasks)

    admin.last_login_at = datetime.now(UTC).replace(tzinfo=None)
    db.commit()

    background_tasks.add_task(send_login_alert, payload.email, True, ip)
    token = create_access_token(admin.email)
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=_cookie_secure(),
        samesite="lax",
        max_age=8 * 60 * 60,
    )
    # JavaScript cannot inspect the HttpOnly access token. This non-sensitive
    # companion cookie lets the UI avoid probing /me when no session exists.
    response.set_cookie(
        key="access_token_present",
        value="1",
        httponly=False,
        secure=_cookie_secure(),
        samesite="lax",
        max_age=8 * 60 * 60,
    )
    return TokenResponse(access_token=token)


@router.post("/auth/logout")
async def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request_token(request)
    if token:
        try:
            payload = decode_access_token(token)
        except Exception:
            payload = None
        if payload:
            now = datetime.now(UTC).replace(tzinfo=None)
            db.query(RevokedToken).filter(RevokedToken.expires_at < now).delete()
            # INSERT OR IGNORE keeps concurrent double-click logout idempotent.
            from sqlalchemy.dialects.sqlite import insert
            db.execute(insert(RevokedToken).values(
                token_hash=token_hash(token),
                expires_at=datetime.fromtimestamp(payload["exp"], UTC).replace(tzinfo=None),
            ).on_conflict_do_nothing())
            db.commit()
    response.delete_cookie(key="access_token", secure=_cookie_secure(), httponly=True, samesite="lax")
    response.delete_cookie(key="access_token_present", secure=_cookie_secure(), httponly=False, samesite="lax")
    return {"message": "Logged out successfully"}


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
async def create_exhibition(
    payload: ExhibitionCreate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    data = payload.model_dump()
    locations_data = data.pop("locations", None)
    # sort_order가 명시되지 않았으면 현재 최대값 + 1로 자동 계산
    if "sort_order" not in payload.model_fields_set:
        max_order = db.query(func.coalesce(func.max(Exhibition.sort_order), 0)).scalar()
        data["sort_order"] = max_order + 1

    loc_objs = []
    if locations_data:
        for idx, loc in enumerate(locations_data):
            if loc.get("city_en") and not loc.get("city_ko"):
                ko_name = await get_korean_city_name(loc["city_en"])
                if ko_name:
                    loc["city_ko"] = ko_name
            loc["sort_order"] = idx
            loc_objs.append(ExhibitionLocation(**loc))
        data["country_id"] = loc_objs[0].country_id
        data["city_ko"] = loc_objs[0].city_ko
        data["city_en"] = loc_objs[0].city_en
        data["latitude"] = loc_objs[0].latitude
        data["longitude"] = loc_objs[0].longitude
    elif data.get("city_en") and not data.get("city_ko"):
        ko_name = await get_korean_city_name(data["city_en"])
        if ko_name:
            data["city_ko"] = ko_name

    exhibition = Exhibition(**data)
    if loc_objs:
        exhibition.locations = loc_objs
    elif data.get("country_id") or data.get("city_en") or data.get("city_ko"):
        exhibition.locations = [ExhibitionLocation(
            country_id=data.get("country_id"),
            city_ko=data.get("city_ko"),
            city_en=data.get("city_en"),
            latitude=data.get("latitude"),
            longitude=data.get("longitude"),
            sort_order=0,
        )]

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
    if len(exhibition_map) != len(payload.exhibition_ids):
        raise HTTPException(status_code=404, detail="Exhibition not found")

    if not payload.exhibition_ids:
        return []

    # Replace the selected slots while preserving all unselected exhibitions.
    all_exhibitions = db.query(Exhibition).order_by(
        Exhibition.sort_order.desc(), Exhibition.created_at.desc(), Exhibition.id.desc()
    ).all()
    requested = iter(payload.exhibition_ids)
    ordered = [exhibition_map[next(requested)] if ex.id in exhibition_map else ex
               for ex in all_exhibitions]
    for index, exhibition in enumerate(ordered):
        exhibition.sort_order = len(ordered) - index

    db.commit()
    return [serialize_exhibition(exhibition_map[ex_id]) for ex_id in payload.exhibition_ids]

@router.patch("/exhibitions/{exhibition_id}", response_model=ExhibitionRead)
async def update_exhibition(
    exhibition_id: int,
    payload: ExhibitionUpdate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibition = db.get(Exhibition, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")

    previous_status = exhibition.status
    dump = payload.model_dump(exclude_unset=True)
    if dump.get("cover_photo_id") is not None:
        cover = db.get(Photo, dump["cover_photo_id"])
        if not cover or cover.exhibition_id != exhibition_id or cover.processing_status != ProcessingStatus.READY:
            raise HTTPException(status_code=422, detail="Cover must be a ready photo belonging to this exhibition")
    locations_data = dump.pop("locations", None)

    for field, value in dump.items():
        setattr(exhibition, field, value)

    if locations_data is not None:
        exhibition.locations.clear()
        new_locs = []
        for idx, loc in enumerate(locations_data):
            if loc.get("city_en") and not loc.get("city_ko"):
                ko_name = await get_korean_city_name(loc["city_en"])
                if ko_name:
                    loc["city_ko"] = ko_name
            loc["sort_order"] = idx
            new_locs.append(ExhibitionLocation(**loc))
        exhibition.locations = new_locs
        if new_locs:
            exhibition.country_id = new_locs[0].country_id
            exhibition.city_ko = new_locs[0].city_ko
            exhibition.city_en = new_locs[0].city_en
            exhibition.latitude = new_locs[0].latitude
            exhibition.longitude = new_locs[0].longitude
        else:
            exhibition.country_id = None
            exhibition.city_ko = None
            exhibition.city_en = None
            exhibition.latitude = None
            exhibition.longitude = None
    elif "city_en" in dump or "city_ko" in dump or "country_id" in dump or "latitude" in dump or "longitude" in dump:
        if exhibition.city_en and not exhibition.city_ko and ("city_en" in dump or "city_ko" in dump):
            ko_name = await get_korean_city_name(exhibition.city_en)
            if ko_name:
                exhibition.city_ko = ko_name
        if exhibition.locations:
            exhibition.locations[0].country_id = exhibition.country_id
            exhibition.locations[0].city_ko = exhibition.city_ko
            exhibition.locations[0].city_en = exhibition.city_en
            exhibition.locations[0].latitude = exhibition.latitude
            exhibition.locations[0].longitude = exhibition.longitude
        elif exhibition.country_id or exhibition.city_en or exhibition.city_ko:
            exhibition.locations = [ExhibitionLocation(
                country_id=exhibition.country_id,
                city_ko=exhibition.city_ko,
                city_en=exhibition.city_en,
                latitude=exhibition.latitude,
                longitude=exhibition.longitude,
                sort_order=0,
            )]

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
    if previous_status != payload.status and payload.status != ExhibitionStatus.HIDDEN and exhibition.published_at is None:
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
@limiter.limit("20/minute")
async def upload_photo(
    exhibition_id: int,
    background_tasks: BackgroundTasks,
    request: Request,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibition = db.get(Exhibition, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")

    try:
        form = await request.form()
        upload_list = [v for k in form for v in form.getlist(k) if hasattr(v, "filename") and hasattr(v, "read")]
    except Exception:
        form = {}
        upload_list = []

    if not upload_list:
        headers_info = {k: v for k, v in request.headers.items() if k.lower() in ("content-type", "content-length")}
        try:
            form_info = {k: [str(v) for v in form.getlist(k)] for k in form}
        except Exception:
            form_info = "Could not parse form data"
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"No photo files found in request. [Headers: {headers_info}] [Form Keys: {form_info}]",
        )

    return await _queue_photo_uploads(
        files=upload_list,
        exhibition_id=exhibition_id,
        background_tasks=background_tasks,
        db=db,
    )


@router.post("/photos", status_code=status.HTTP_202_ACCEPTED)
@limiter.limit("20/minute")
async def upload_photo_standalone(
    background_tasks: BackgroundTasks,
    request: Request,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Upload photos without associating them to an exhibition (gallery-only photos)."""
    try:
        form = await request.form()
        upload_list = [v for k in form for v in form.getlist(k) if hasattr(v, "filename") and hasattr(v, "read")]
    except Exception:
        form = {}
        upload_list = []

    if not upload_list:
        headers_info = {k: v for k, v in request.headers.items() if k.lower() in ("content-type", "content-length")}
        try:
            form_info = {k: [str(v) for v in form.getlist(k)] for k in form}
        except Exception:
            form_info = "Could not parse form data"
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"No photo files found in request. [Headers: {headers_info}] [Form Keys: {form_info}]",
        )

    return await _queue_photo_uploads(
        files=upload_list,
        exhibition_id=None,
        background_tasks=background_tasks,
        db=db,
    )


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
    return [serialize_photo(photo) for photo in photos]


class _PhotoAssign(BaseModel):
    exhibition_id: int


@router.patch("/photos/{photo_id}/assign", response_model=PhotoStatusResponse)
def assign_photo_to_exhibition(
    photo_id: int,
    payload: _PhotoAssign,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Assign or move a photo and repair both exhibitions' covers atomically."""
    photo = db.get(Photo, photo_id)
    if not photo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found")
    exhibition = db.get(Exhibition, payload.exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")
    previous_exhibition_id = photo.exhibition_id
    photo.exhibition_id = payload.exhibition_id
    db.flush()
    affected_ids = {payload.exhibition_id}
    if previous_exhibition_id is not None:
        affected_ids.add(previous_exhibition_id)
    exhibitions = (
        db.query(Exhibition)
        .options(selectinload(Exhibition.photos))
        .populate_existing()
        .filter(Exhibition.id.in_(affected_ids))
        .all()
    )
    for exhibition in exhibitions:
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
@limiter.limit("60/minute")
def get_content_public(request: Request, db: Session = Depends(get_db)):
    """Public endpoint — no auth required — for visitor pages to load site copy."""
    rows = db.query(SiteContent).filter(~SiteContent.key.startswith("system.")).order_by(SiteContent.key).all()
    return _content_response(rows)


@router.get("/content", response_model=SiteContentRead)
def get_content(
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    rows = db.query(SiteContent).order_by(SiteContent.key).all()
    return _content_response(rows)


@router.patch("/content/system", response_model=SiteContentRead)
def update_system_settings(
    payload: SystemSettingsUpdate,
    request: Request,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    rows = db.query(SiteContent).filter(SiteContent.key.in_(payload.items)).all()
    rows_by_key = {row.key: row for row in rows}
    missing = set(payload.items) - set(rows_by_key)
    if missing:
        raise HTTPException(status_code=404, detail=f"Content key not found: {sorted(missing)[0]}")

    try:
        for key, value in payload.items.items():
            row = rows_by_key[key]
            row.value_ko = value
            row.value_en = value
        db.flush()
        if hasattr(request.app.state, "scheduler"):
            configure_scheduler(request.app.state.scheduler, load_scheduler_config(db))
        db.commit()
    except Exception:
        db.rollback()
        raise

    updated = [rows_by_key[key] for key in payload.items]
    return _content_response(updated)


@router.patch("/content", response_model=SiteContentItem)
def update_content(
    payload: SiteContentUpdate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    row = db.query(SiteContent).filter(SiteContent.key == payload.key).first()
    if not row:
        raise HTTPException(status_code=404, detail="Content key not found")
    if row.key.startswith("system."):
        raise HTTPException(status_code=400, detail="System settings must be updated together")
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


@router.post("/backups", status_code=status.HTTP_202_ACCEPTED)
def trigger_backup(background_tasks: BackgroundTasks, _: Admin = Depends(get_current_admin)):
    background_tasks.add_task(create_backup, True)
    return {"message": "Backup started"}

@router.get("/backups/status")
def backup_status(_: Admin = Depends(get_current_admin)):
    return get_backup_status()


@router.post("/backups/{filename}/restore", status_code=status.HTTP_200_OK)
def trigger_restore(
    filename: str,
    request: Request,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    # Authentication is complete. Release this request's shared lease before
    # acquiring the exclusive restore lease; any other active session rejects it.
    db.close()
    restore_backup(filename)
    if hasattr(request.app.state, "scheduler"):
        with db_context() as restored_db:
            configure_scheduler(request.app.state.scheduler, load_scheduler_config(restored_db))
    return {"message": "Restore successful"}


@router.delete("/backups/{filename}", status_code=status.HTTP_204_NO_CONTENT)
def delete_backup_endpoint(
    filename: str,
    _: Admin = Depends(get_current_admin),
):
    delete_backup(filename)


@router.get("/backups/{filename}/download")
def download_backup(
    filename: str,
    _: Admin = Depends(get_current_admin),
):
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    backup_path = get_backups_dir() / filename
    if not backup_path.exists() or not backup_path.is_file():
        raise HTTPException(status_code=404, detail="Backup archive not found")
    return FileResponse(path=backup_path, filename=filename, media_type="application/gzip")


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
