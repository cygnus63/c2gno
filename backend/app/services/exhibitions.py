from __future__ import annotations

from sqlalchemy.orm import Session, selectinload

from ..models import Exhibition, ExhibitionStatus, ProcessingStatus, utcnow_naive


def get_exhibition_with_photos(db: Session, exhibition_id: int | None) -> Exhibition | None:
    return (
        db.query(Exhibition)
        .options(selectinload(Exhibition.photos))
        .filter(Exhibition.id == exhibition_id)
        .first()
    )


def stamp_published_at(exhibition: Exhibition, previous_status: ExhibitionStatus) -> None:
    """Set published_at the first time an exhibition leaves HIDDEN via a status change."""
    if previous_status != exhibition.status and exhibition.status != ExhibitionStatus.HIDDEN and exhibition.published_at is None:
        exhibition.published_at = utcnow_naive()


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
