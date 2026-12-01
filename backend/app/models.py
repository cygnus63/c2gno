from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .core.database import Base


def utcnow_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class ExhibitionStatus(StrEnum):
    ACTIVE = "ACTIVE"
    ENDED = "ENDED"
    HIDDEN = "HIDDEN"


class ProcessingStatus(StrEnum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    READY = "READY"
    FAILED = "FAILED"


class Admin(Base):
    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(512))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class Exhibition(Base):
    __tablename__ = "exhibitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title_ko: Mapped[str] = mapped_column(String(255))
    title_en: Mapped[str] = mapped_column(String(255))
    description_ko: Mapped[str] = mapped_column(Text, default="")
    description_en: Mapped[str] = mapped_column(Text, default="")
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    status: Mapped[ExhibitionStatus] = mapped_column(
        Enum(ExhibitionStatus),
        default=ExhibitionStatus.HIDDEN,
        index=True,
    )
    show_in_gallery: Mapped[bool] = mapped_column(Boolean, default=True)
    cover_photo_id: Mapped[int | None] = mapped_column(ForeignKey("photos.id"), nullable=True)
    country_id: Mapped[str | None] = mapped_column(String(3), nullable=True)
    city_ko: Mapped[str | None] = mapped_column(String(100), nullable=True)
    city_en: Mapped[str | None] = mapped_column(String(100), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utcnow_naive,
        onupdate=utcnow_naive,
    )

    photos: Mapped[list["Photo"]] = relationship(
        back_populates="exhibition",
        cascade="all, delete-orphan",
        foreign_keys="Photo.exhibition_id",
    )
    locations: Mapped[list["ExhibitionLocation"]] = relationship(
        back_populates="exhibition",
        cascade="all, delete-orphan",
        order_by="ExhibitionLocation.sort_order",
        lazy="selectin",
    )


class ExhibitionLocation(Base):
    __tablename__ = "exhibition_locations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exhibition_id: Mapped[int] = mapped_column(ForeignKey("exhibitions.id", ondelete="CASCADE"), index=True)
    country_id: Mapped[str | None] = mapped_column(String(3), nullable=True)
    city_ko: Mapped[str | None] = mapped_column(String(100), nullable=True)
    city_en: Mapped[str | None] = mapped_column(String(100), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    exhibition: Mapped["Exhibition"] = relationship("Exhibition", back_populates="locations")


class Photo(Base):
    __tablename__ = "photos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exhibition_id: Mapped[int | None] = mapped_column(ForeignKey("exhibitions.id"), index=True, nullable=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    storage_key: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    lens: Mapped[str | None] = mapped_column(String(255), nullable=True)
    aperture: Mapped[float | None] = mapped_column(Float, nullable=True)
    shutter_speed: Mapped[str | None] = mapped_column(String(64), nullable=True)
    iso: Mapped[int | None] = mapped_column(Integer, nullable=True)
    webp_path: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    thumb_path: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    processing_status: Mapped[ProcessingStatus] = mapped_column(
        Enum(ProcessingStatus),
        default=ProcessingStatus.PENDING,
        index=True,
    )

    # Unified sort key: EXIF datetime → filename datetime → filename number → created_at
    # Stored as a Unix timestamp float for easy numeric comparison
    sort_key: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)

    exhibition: Mapped[Exhibition | None] = relationship(
        back_populates="photos",
        foreign_keys=[exhibition_id],
    )


class SiteContent(Base):
    """Key/value store for editable site copy (Home, About, etc.)."""
    __tablename__ = "site_content"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    value_ko: Mapped[str] = mapped_column(Text, default="")
    value_en: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utcnow_naive,
        onupdate=utcnow_naive,
    )


class VisitorLog(Base):
    __tablename__ = "visitor_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ip_address: Mapped[str] = mapped_column(String(45), index=True)
    path: Mapped[str] = mapped_column(String(1024))
    user_agent: Mapped[str] = mapped_column(Text, default="")
    is_bot: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, index=True)
