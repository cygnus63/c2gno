"""Derived (watermarked/thumbnail) media. Photos of HIDDEN exhibitions are served to admins only."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..core.database import get_db
from ..core.deps import request_token
from ..core.security import decode_access_token, token_hash
from ..models import Admin, ExhibitionStatus, Photo, RevokedToken


router = APIRouter()


media_root = get_settings().nas_photo_root


def _is_admin(request: Request, db: Session) -> bool:
    token = request_token(request)
    if not token:
        return False
    try:
        payload = decode_access_token(token)
        if db.get(RevokedToken, token_hash(token)):
            return False
        admin = db.query(Admin).filter(Admin.email == payload.get("sub")).first()
        return admin is not None and admin.is_active
    except Exception:
        return False


@router.get("/media/derived/{folder}/{filename}")
def serve_derived_media(
    folder: str,
    filename: str,
    request: Request,
    db: Session = Depends(get_db)
):
    if folder not in ("webp", "thumbs"):
        raise HTTPException(status_code=404, detail="Not found")

    path_val = f"derived/{folder}/{filename}"

    media_column = Photo.webp_path if folder == "webp" else Photo.thumb_path
    photo = db.query(Photo).filter(media_column == path_val).first()

    if photo and photo.exhibition:
        if photo.exhibition.status == ExhibitionStatus.HIDDEN:
            if not _is_admin(request, db):
                raise HTTPException(status_code=404, detail="Not found")

    file_path = media_root / path_val
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Not found")

    return FileResponse(
        file_path,
        headers={"Cache-Control": "private, no-cache, max-age=0"}
    )
