from __future__ import annotations

from .storage import media_url
from ..models import Exhibition, ExhibitionLocation, Photo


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


def serialize_location(location: ExhibitionLocation) -> dict:
    return {
        "id": location.id,
        "country_id": location.country_id,
        "city_ko": location.city_ko,
        "city_en": location.city_en,
        "latitude": location.latitude,
        "longitude": location.longitude,
        "sort_order": location.sort_order,
    }


def serialize_exhibition(exhibition: Exhibition, include_photos: bool = True) -> dict:
    photos = []
    if include_photos:
        photos = [
            serialize_photo(photo)
            for photo in sorted(
                exhibition.photos,
                # sort_key ASC (oldest first); fall back to id so photos without sort_key
                # still appear in a consistent order.
                key=lambda item: (item.sort_key if item.sort_key is not None else item.id),
            )
        ]

    locations = []
    if hasattr(exhibition, "locations") and exhibition.locations is not None:
        locations = [
            serialize_location(loc)
            for loc in sorted(
                exhibition.locations,
                key=lambda item: (item.sort_order, item.id if item.id is not None else 0),
            )
        ]
    if not locations and (exhibition.country_id or exhibition.city_en or exhibition.city_ko):
        locations = [{
            "id": 0,
            "country_id": exhibition.country_id,
            "city_ko": exhibition.city_ko,
            "city_en": exhibition.city_en,
            "latitude": exhibition.latitude,
            "longitude": exhibition.longitude,
            "sort_order": 0,
        }]

    country_id = locations[0]["country_id"] if locations else exhibition.country_id
    city_ko = locations[0]["city_ko"] if locations else exhibition.city_ko
    city_en = locations[0]["city_en"] if locations else exhibition.city_en
    latitude = locations[0]["latitude"] if locations else exhibition.latitude
    longitude = locations[0]["longitude"] if locations else exhibition.longitude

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
        "country_id": country_id,
        "city_ko": city_ko,
        "city_en": city_en,
        "latitude": latitude,
        "longitude": longitude,
        "locations": locations,
        "photos": photos,
    }
