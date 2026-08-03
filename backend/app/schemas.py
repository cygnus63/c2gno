from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from .models import ExhibitionStatus, ProcessingStatus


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
    latitude: float | None = None
    longitude: float | None = None
    sort_order: int = 0


class ExhibitionLocationRead(BaseModel):
    id: int
    country_id: str | None = None
    city_ko: str | None = None
    city_en: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    sort_order: int = 0

    model_config = ConfigDict(from_attributes=True)


class ExhibitionCreate(BaseModel):
    title_ko: str
    title_en: str
    description_ko: str = ""
    description_en: str = ""
    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    status: ExhibitionStatus = ExhibitionStatus.HIDDEN
    show_in_gallery: bool = True
    sort_order: int = 100
    country_id: str | None = None
    city_ko: str | None = None
    city_en: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    locations: list[ExhibitionLocationCreate] | None = None


class ExhibitionUpdate(BaseModel):
    """All fields are optional — only provided fields will be updated (true PATCH)."""
    title_ko: str | None = None
    title_en: str | None = None
    description_ko: str | None = None
    description_en: str | None = None
    slug: str | None = Field(default=None, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    status: ExhibitionStatus | None = None
    show_in_gallery: bool | None = None
    sort_order: int | None = None
    cover_photo_id: int | None = None
    country_id: str | None = None
    city_ko: str | None = None
    city_en: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    locations: list[ExhibitionLocationCreate] | None = None


class ExhibitionStatusUpdate(BaseModel):
    status: ExhibitionStatus


class ExhibitionOrderUpdate(BaseModel):
    sort_order: int


class ExhibitionReorder(BaseModel):
    exhibition_ids: list[int]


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
    latitude: float | None = None
    longitude: float | None = None
    locations: list[ExhibitionLocationRead] = Field(default_factory=list)
    photos: list[PhotoRead] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class FeedItem(BaseModel):
    exhibition_slug: str
    exhibition_title_ko: str
    exhibition_title_en: str
    photo: PhotoRead


class FeedResponse(BaseModel):
    items: list[FeedItem]
    next_cursor: int | None = None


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
