from __future__ import annotations

from ..models import Exhibition, Photo
from .storage import media_url


def serialize_photo(photo: Photo) -> dict:
    return {
        "id": photo.id,
        "exhibition_id": photo.exhibition_id,
        "original_filename": photo.original_filename,
        "width": photo.width,
        "height": photo.height,
        "lens": photo.lens,
        "aperture": photo.aperture,
        "shutter_speed": photo.shutter_speed,
        "iso": photo.iso,
        "captured_at": photo.captured_at,
        "webp_url": media_url(photo.webp_path),
        "thumb_url": media_url(photo.thumb_path),

        "processing_status": photo.processing_status,
    }


def serialize_exhibition(exhibition: Exhibition, include_photos: bool = True) -> dict:
    return {
        "id": exhibition.id,
        "title_ko": exhibition.title_ko,
        "title_en": exhibition.title_en,
        "description_ko": exhibition.description_ko,
        "description_en": exhibition.description_en,
        "slug": exhibition.slug,
        "status": exhibition.status,
        "show_in_gallery": exhibition.show_in_gallery,
        "sort_order": exhibition.sort_order,
        "published_at": exhibition.published_at,
        "cover_photo_id": exhibition.cover_photo_id,
        "photos": [
            serialize_photo(photo)
            for photo in sorted(
                exhibition.photos,
                # sort_key ASC (oldest first); fall back to id so photos without sort_key
                # still appear in a consistent order
                key=lambda item: (item.sort_key if item.sort_key is not None else item.id),
            )
            if include_photos
        ],
    }
