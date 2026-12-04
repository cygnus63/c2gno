"""Derived (watermarked/thumbnail) media. Photos of HIDDEN exhibitions are served to admins only."""

from __future__ import annotations

import os
import stat
from email.utils import parsedate_to_datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..core.database import get_db
from ..core.deps import request_token
from ..core.security import decode_access_token, token_hash
from ..models import Admin, Exhibition, ExhibitionStatus, Photo, RevokedToken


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


def _is_not_modified(request: Request, etag: str, last_modified: str) -> bool:
    """RFC 9110 conditional GET: If-None-Match (weak comparison) wins over If-Modified-Since."""
    if_none_match = request.headers.get("if-none-match")
    if if_none_match is not None:
        tags = [tag.strip() for tag in if_none_match.split(",")]
        return "*" in tags or any(tag.removeprefix("W/") == etag for tag in tags)
    if_modified_since = request.headers.get("if-modified-since")
    if not if_modified_since:
        return False
    try:
        return parsedate_to_datetime(if_modified_since) >= parsedate_to_datetime(last_modified)
    except (TypeError, ValueError):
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

    # One query for the owning exhibition's status (no row: unknown or unassigned photo).
    media_column = Photo.webp_path if folder == "webp" else Photo.thumb_path
    owner = (
        db.query(Exhibition.status)
        .join(Photo, Photo.exhibition_id == Exhibition.id)
        .filter(media_column == path_val)
        .first()
    )
    if owner is not None and owner.status == ExhibitionStatus.HIDDEN:
        if not _is_admin(request, db):
            raise HTTPException(status_code=404, detail="Not found")

    file_path = media_root / path_val
    try:
        stat_result = os.stat(file_path)
    except (OSError, ValueError):
        raise HTTPException(status_code=404, detail="Not found")
    if not stat.S_ISREG(stat_result.st_mode):
        raise HTTPException(status_code=404, detail="Not found")

    # no-cache makes browsers revalidate every use; answer unchanged files with 304
    # (after the access check above) instead of re-sending the whole image.
    response = FileResponse(
        file_path,
        headers={"Cache-Control": "private, no-cache, max-age=0"},
        stat_result=stat_result,
    )
    if _is_not_modified(request, response.headers["etag"], response.headers["last-modified"]):
        return Response(
            status_code=304,
            headers={name: response.headers[name] for name in ("cache-control", "etag", "last-modified")},
        )
    return response
