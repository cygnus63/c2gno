from __future__ import annotations

import logging
from datetime import UTC, datetime

import httpx

from .auth import hash_password
from .config import get_settings
from .database import db_context
from .media import extract_exif, extract_numeric_suffix, parse_filename_datetime
from .models import Admin, Exhibition, ExhibitionLocation, ExhibitionStatus, Photo, ProcessingStatus, SiteContent
from .storage import build_storage_key, delete_media_file, media_url, save_assets

logger = logging.getLogger(__name__)

_DEFAULT_CONTENT: list[dict] = [
    {"key": "home.eyebrow",        "value_ko": "Online Photography Exhibition", "value_en": "Online Photography Exhibition"},
    {"key": "home.hero_title",     "value_ko": "Capture Moments, Treasure Memories", "value_en": "Capture Moments, Treasure Memories"},
    {"key": "home.hero_body",      "value_ko": "그가 담은 순간들을 기록하다", "value_en": "Hold fleeting moments and turn them into memories that stay."},
    {"key": "home.preview_eyebrow","value_ko": "Preview", "value_en": "Preview"},
    {"key": "about.name",          "value_ko": "SUNGHOON KIM", "value_en": "SUNGHOON KIM"},
    {"key": "about.role",          "value_ko": "Photographer", "value_en": "Photographer"},
    {"key": "about.bio",           "value_ko": "기억은 사라지고 장면은 흐려집니다. 그래서 사진으로 순간을 붙잡고, 오래 남을 감각을 기록합니다.", "value_en": "Memories fade and scenes soften. Photography is how I hold onto a moment and preserve what it felt like."},
    {"key": "about.quote",         "value_ko": "\"영원한 기억은 없습니다. 그래서 기록이 필요합니다.\"", "value_en": "\"There are no eternal memories, so we need to record them.\""},
    {"key": "about.link_1_label",  "value_ko": "Unsplash",   "value_en": "Unsplash"},
    {"key": "about.link_1_url",    "value_ko": "https://unsplash.com/@c2gno", "value_en": "https://unsplash.com/@c2gno"},
    {"key": "about.link_2_label",  "value_ko": "Instagram",  "value_en": "Instagram"},
    {"key": "about.link_2_url",    "value_ko": "https://www.instagram.com/c2gno/", "value_en": "https://www.instagram.com/c2gno/"},
    {"key": "about.link_3_label",  "value_ko": "Email",      "value_en": "Email"},
    {"key": "about.link_3_url",    "value_ko": "mailto:cigno@cigno.kr", "value_en": "mailto:cigno@cigno.kr"},

    {"key": "system.alert_login",        "value_ko": "true", "value_en": "true"},
    {"key": "system.alert_attack",       "value_ko": "true", "value_en": "true"},
    {"key": "system.alert_weekly",       "value_ko": "true", "value_en": "true"},
    {"key": "system.alert_visitor",      "value_ko": "false", "value_en": "false"},
    {"key": "system.weekly_report_day",  "value_ko": "mon", "value_en": "mon"},
    {"key": "system.weekly_report_hour", "value_ko": "9", "value_en": "9"},
    {"key": "system.auto_backup",        "value_ko": "false", "value_en": "false"},
    {"key": "system.auto_backup_day",    "value_ko": "sun", "value_en": "sun"},
    {"key": "system.auto_backup_hour",   "value_ko": "3", "value_en": "3"},
]


def seed_admin() -> None:
    settings = get_settings()
    settings.db_file_path.parent.mkdir(parents=True, exist_ok=True)
    with db_context() as db:
        existing = db.query(Admin).filter(Admin.email == settings.admin_email).first()
        if existing:
            return
        admin = Admin(
            email=settings.admin_email,
            password_hash=hash_password(settings.admin_password),
            is_active=True,
        )
        db.add(admin)


def seed_content() -> None:
    with db_context() as db:
        for item in _DEFAULT_CONTENT:
            exists = db.query(SiteContent).filter(SiteContent.key == item["key"]).first()
            if not exists:
                db.add(SiteContent(**item))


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


def process_photo_job(photo_id: int, exhibition_id: int | None, original_filename: str, content: bytes) -> None:
    with db_context() as db:
        photo = db.get(Photo, photo_id)
        if not photo:
            return
        photo.processing_status = ProcessingStatus.PROCESSING

        try:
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
                    exhibition.published_at = datetime.now(UTC).replace(tzinfo=None)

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

def _nominatim_user_agent() -> str:
    contact = get_settings().nominatim_contact
    return f"c2gno-agent/1.0 ({contact})" if contact else "c2gno-agent/1.0"


async def get_korean_city_name(city_en: str) -> str | None:
    if not city_en:
        return None
    try:
        headers = {"User-Agent": _nominatim_user_agent()}
        url = f"https://nominatim.openstreetmap.org/search?city={city_en}&format=json&accept-language=ko"
        async with httpx.AsyncClient() as client:
            r = await client.get(url, headers=headers, timeout=5.0)
            r.raise_for_status()
            data = r.json()
            if data and isinstance(data, list) and len(data) > 0:
                return data[0].get("name")
    except Exception as e:
        logger.warning(f"Failed to fetch Korean city name for {city_en}: {e}")
    return None


def repair_exhibition_cover(exhibition: Exhibition) -> None:
    if exhibition.cover_photo_id and any(photo.id == exhibition.cover_photo_id for photo in exhibition.photos):
        return
    ready_photo = next(
        (
            photo
            for photo in sorted(
                exhibition.photos,
                key=lambda item: -(item.sort_key if item.sort_key is not None else item.id),
            )
            if photo.processing_status == ProcessingStatus.READY
        ),
        None,
    )
    exhibition.cover_photo_id = ready_photo.id if ready_photo else None
