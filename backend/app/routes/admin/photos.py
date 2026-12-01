from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.deps import get_current_admin
from ...models import Admin, Exhibition, Photo, ProcessingStatus
from ...schemas import PhotoRead, PhotoStatusResponse
from ...services.exhibitions import get_exhibition_with_photos, repair_exhibition_cover
from ...services.photos import delete_photo_assets, process_photo_job

router = APIRouter()


async def _enqueue_photo_uploads(
    files: list[UploadFile],
    exhibition_id: int | None,
    background_tasks: BackgroundTasks,
    db: Session,
):
    """Create PENDING Photo rows and schedule background processing for each uploaded file.

    Returns a single `{"photo_id", "processing_status"}` dict for one file, else `{"items": [...]}`.
    """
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

    return await _enqueue_photo_uploads(files, exhibition_id, background_tasks, db)


@router.post("/photos", status_code=status.HTTP_202_ACCEPTED)
async def upload_photo_standalone(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Upload photos without associating them to an exhibition (gallery-only photos)."""
    return await _enqueue_photo_uploads(files, None, background_tasks, db)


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


# Kept in this module (not schemas.py): its class name is the OpenAPI component name.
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
    exhibition = get_exhibition_with_photos(db, payload.exhibition_id)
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
    exhibition = get_exhibition_with_photos(db, exhibition_id)
    if exhibition:
        repair_exhibition_cover(exhibition)

    db.commit()
