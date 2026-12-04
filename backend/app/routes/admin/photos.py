from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy.orm import selectinload, Session

from ...core.database import get_db
from ...core.deps import get_current_admin
from ...core.limiter import limiter
from ...models import Admin, Exhibition, Photo, ProcessingStatus
from ...schemas import PhotoRead, PhotoStatusResponse
from ...services.exhibitions import get_exhibition_with_photos, repair_exhibition_cover
from ...services.photos import delete_photo_assets, process_photo_job
from ...services.serializers import serialize_photo
from ...services.storage import stage_upload


router = APIRouter()


ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png"}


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


async def _photo_files_from_request(request: Request) -> list[UploadFile]:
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

    return upload_list


async def _queue_photo_uploads(
    *,
    files: list[UploadFile],
    exhibition_id: int | None,
    background_tasks: BackgroundTasks,
    db: Session,
) -> dict:
    _validate_image_uploads(files)
    accepted: list[dict] = []
    staged_uploads: list[Path] = []
    try:
        for file in files:
            # Queue a temp-file path, not the bytes (process_photo_job reads and deletes it).
            staged = await run_in_threadpool(stage_upload, file.file)
            staged_uploads.append(staged)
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
                staged,
            )
        db.commit()
    except BaseException:
        # The queued jobs never run when the request fails; drop their staged files.
        for staged in staged_uploads:
            staged.unlink(missing_ok=True)
        raise
    if len(accepted) == 1:
        return accepted[0]
    return {"items": accepted}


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

    upload_list = await _photo_files_from_request(request)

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
    upload_list = await _photo_files_from_request(request)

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
    exhibition = get_exhibition_with_photos(db, exhibition_id)
    if exhibition:
        repair_exhibition_cover(exhibition)

    db.commit()
