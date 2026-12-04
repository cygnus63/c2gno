"""Photo processing pipeline: background job, startup recovery, asset cleanup."""

from __future__ import annotations

import logging

from datetime import datetime
from pathlib import Path

from .photo_metadata import extract_exif, extract_numeric_suffix, parse_filename_datetime
from .storage import build_storage_key, delete_media_file, save_assets
from ..core.config import get_settings
from ..core.database import db_context
from ..models import Exhibition, ExhibitionStatus, Photo, ProcessingStatus, utcnow_naive


logger = logging.getLogger(__name__)


def process_photo_job(photo_id: int, exhibition_id: int | None, original_filename: str, staged_upload: Path) -> None:
    """Background job for one uploaded file (staged by storage.stage_upload); always removes the staged file."""
    try:
        _process_photo(photo_id, exhibition_id, original_filename, staged_upload)
    finally:
        staged_upload.unlink(missing_ok=True)


def _process_photo(photo_id: int, exhibition_id: int | None, original_filename: str, staged_upload: Path) -> None:
    with db_context() as db:
        photo = db.get(Photo, photo_id)
        if not photo:
            return
        photo.processing_status = ProcessingStatus.PROCESSING

        try:
            # Read only now: one file in memory at a time while a batch is processed.
            content = staged_upload.read_bytes()
            storage_key = build_storage_key(original_filename)
            assets = save_assets(storage_key, content)
            exif = extract_exif(content)

            photo.storage_key = assets.storage_key
            photo.width = assets.width
            photo.height = assets.height
            photo.webp_path = assets.webp_path
            photo.thumb_path = assets.thumb_path
            photo.captured_at = exif["captured_at"]
            photo.lens = exif["lens"]
            photo.aperture = exif["aperture"]
            photo.shutter_speed = exif["shutter_speed"]
            photo.iso = exif["iso"]

            # Determine sort_key: EXIF > filename datetime > filename number > created_at
            sort_dt: datetime | None = exif["captured_at"]
            if sort_dt is None:
                sort_dt = parse_filename_datetime(original_filename)
            if sort_dt is not None:
                photo.sort_key = sort_dt.timestamp()
            else:
                num = extract_numeric_suffix(original_filename)
                if num is not None:
                    # Use numeric suffix as-is (relative ordering within exhibition)
                    photo.sort_key = float(num)
                else:
                    photo.sort_key = photo.created_at.timestamp() if photo.created_at else None

            photo.processing_status = ProcessingStatus.READY

            if exhibition_id is not None:
                exhibition = db.get(Exhibition, exhibition_id)
                if exhibition and exhibition.cover_photo_id is None:
                    exhibition.cover_photo_id = photo.id
                if exhibition and exhibition.status != ExhibitionStatus.HIDDEN and exhibition.published_at is None:
                    exhibition.published_at = utcnow_naive()

        except Exception:
            logger.exception("Failed to process photo %d (%s) for exhibition %r", photo_id, original_filename, exhibition_id)
            photo.processing_status = ProcessingStatus.FAILED


def retry_incomplete_jobs() -> None:
    settings = get_settings()
    settings.nas_photo_root.mkdir(parents=True, exist_ok=True)
    with db_context() as db:
        pending = (
            db.query(Photo)
            .filter(Photo.processing_status.in_([ProcessingStatus.PENDING, ProcessingStatus.PROCESSING]))
            .all()
        )
        for photo in pending:
            photo.processing_status = ProcessingStatus.FAILED


def delete_photo_assets(photo: Photo) -> None:
    delete_media_file(photo.webp_path)
    delete_media_file(photo.thumb_path)
    original_relative = f"originals/{photo.storage_key}" if photo.storage_key else None
    delete_media_file(original_relative)
