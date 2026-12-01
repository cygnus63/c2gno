from __future__ import annotations

from datetime import datetime

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from .models import ExhibitionStatus, ProcessingStatus


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Latitude = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    email: str
    password: str


class AdminIdentity(BaseModel):
    id: int
    email: str


class ExhibitionLocationCreate(BaseModel):
    country_id: str | None = None
    city_ko: str | None = None
    city_en: str | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    sort_order: int = 0


class ExhibitionLocationRead(BaseModel):
    id: int
    country_id: str | None = None
    city_ko: str | None = None
    city_en: str | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    sort_order: int = 0

    model_config = ConfigDict(from_attributes=True)


class ExhibitionCreate(BaseModel):
    title_ko: Title
    title_en: Title
    description_ko: str = ""
    description_en: str = ""
    slug: str = Field(max_length=255, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    status: ExhibitionStatus = ExhibitionStatus.HIDDEN
    show_in_gallery: bool = True
    sort_order: int = 100
    country_id: str | None = None
    city_ko: str | None = None
    city_en: str | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    locations: list[ExhibitionLocationCreate] | None = None


class ExhibitionUpdate(BaseModel):
    """All fields are optional — only provided fields will be updated (true PATCH)."""
    title_ko: Title | None = None
    title_en: Title | None = None
    description_ko: str | None = None
    description_en: str | None = None
    slug: str | None = Field(default=None, max_length=255, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    status: ExhibitionStatus | None = None
    show_in_gallery: bool | None = None
    sort_order: int | None = None
    cover_photo_id: int | None = None
    country_id: str | None = None
    city_ko: str | None = None
    city_en: str | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    locations: list[ExhibitionLocationCreate] | None = None


    @field_validator("title_ko", "title_en", "description_ko", "description_en", "slug", "status", "show_in_gallery", "sort_order", "locations", mode="before")
    @classmethod
    def reject_explicit_null(cls, value):
        if value is None:
            raise ValueError("This field cannot be null; omit it to leave it unchanged")
        return value


class ExhibitionStatusUpdate(BaseModel):
    status: ExhibitionStatus


class ExhibitionOrderUpdate(BaseModel):
    sort_order: int


class ExhibitionReorder(BaseModel):
    exhibition_ids: list[int]

    @field_validator("exhibition_ids")
    @classmethod
    def unique_ids(cls, values):
        if len(set(values)) != len(values):
            raise ValueError("Exhibition IDs must be unique")
        return values


class PhotoStatusResponse(BaseModel):
    id: int
    processing_status: ProcessingStatus
    webp_path: str | None = None
    thumb_path: str | None = None

    model_config = ConfigDict(from_attributes=True)


class PhotoRead(BaseModel):
    id: int
    exhibition_id: int | None = None
    original_filename: str
    width: int | None = None
    height: int | None = None
    lens: str | None = None
    aperture: float | None = None
    shutter_speed: str | None = None
    iso: int | None = None
    captured_at: datetime | None = None
    webp_url: str | None = None
    thumb_url: str | None = None

    processing_status: ProcessingStatus

    model_config = ConfigDict(from_attributes=True)


class ExhibitionRead(BaseModel):
    id: int
    title_ko: str
    title_en: str
    description_ko: str
    description_en: str
    slug: str
    status: ExhibitionStatus
    show_in_gallery: bool
    sort_order: int
    published_at: datetime | None
    cover_photo_id: int | None
    country_id: str | None = None
    city_ko: str | None = None
    city_en: str | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    locations: list[ExhibitionLocationRead] = Field(default_factory=list)
    photos: list[PhotoRead] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ExhibitionSummaryRead(ExhibitionRead):
    # List views receive a representative image; full photos are on the detail endpoint.
    cover_photo: PhotoRead | None = None


class FeedItem(BaseModel):
    exhibition_slug: str
    exhibition_title_ko: str
    exhibition_title_en: str
    photo: PhotoRead


class FeedResponse(BaseModel):
    items: list[FeedItem]
    next_cursor: str | None = None


class OgResponse(BaseModel):
    title: str
    description: str
    image_url: str | None = None
    url: str


class SiteContentItem(BaseModel):
    key: str
    value_ko: str
    value_en: str


class SiteContentRead(BaseModel):
    items: list[SiteContentItem]


class SiteContentUpdate(BaseModel):
    key: str
    value_ko: str | None = None
    value_en: str | None = None


class SystemSettingsUpdate(BaseModel):
    items: dict[str, str] = Field(min_length=1, max_length=16)

    @field_validator("items")
    @classmethod
    def validate_system_settings(cls, items: dict[str, str]):
        boolean_keys = {
            "system.alert_visitor",
            "system.alert_login",
            "system.alert_attack",
            "system.alert_weekly",
            "system.auto_backup",
        }
        day_keys = {"system.weekly_report_day", "system.auto_backup_day"}
        hour_keys = {"system.weekly_report_hour", "system.auto_backup_hour"}
        allowed_keys = boolean_keys | day_keys | hour_keys
        unknown = set(items) - allowed_keys
        if unknown:
            raise ValueError(f"Unsupported system setting: {sorted(unknown)[0]}")
        for key, value in items.items():
            if key in boolean_keys and value not in {"true", "false"}:
                raise ValueError(f"{key} must be true or false")
            if key in day_keys and value not in {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}:
                raise ValueError(f"{key} must be a valid weekday")
            if key in hour_keys:
                try:
                    hour = int(value)
                except ValueError as exc:
                    raise ValueError(f"{key} must be an integer hour") from exc
                if str(hour) != value or not 0 <= hour <= 23:
                    raise ValueError(f"{key} must be between 0 and 23")
        return items
