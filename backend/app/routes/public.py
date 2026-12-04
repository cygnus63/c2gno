from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import aliased, lazyload, selectinload, Session

from ..core.config import get_settings
from ..core.database import get_db
from ..core.limiter import limiter
from ..models import Exhibition, ExhibitionStatus, Photo, ProcessingStatus
from ..schemas import ExhibitionRead, ExhibitionSummaryRead, FeedResponse, OgResponse
from ..services.serializers import serialize_exhibition, serialize_photo
from ..services.storage import media_url


router = APIRouter(prefix="/api/public", tags=["public"])


@router.get("/feed", response_model=FeedResponse)
@limiter.limit("60/minute")
def ended_feed(
    request: Request,
    cursor: str | None = Query(default=None),
    limit: int = Query(default=12, ge=1, le=40),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Photo, Exhibition)
        .join(Exhibition, Photo.exhibition_id == Exhibition.id)
        .filter(
            Exhibition.show_in_gallery.is_(True),
            Exhibition.status != ExhibitionStatus.HIDDEN,
            Photo.processing_status == ProcessingStatus.READY,
        )
    )

    if cursor:
        try:
            c_exh_order_str, c_photo_sort_str, c_photo_id_str = cursor.split("_")
            c_exh_order = int(c_exh_order_str)
            c_photo_id = int(c_photo_id_str)
            if c_photo_id < 0:
                raise ValueError("Photo ID must be non-negative")
            
            if c_photo_sort_str == "none":
                query = query.filter(
                    or_(
                        Exhibition.sort_order < c_exh_order,
                        and_(
                            Exhibition.sort_order == c_exh_order,
                            Photo.sort_key.is_(None),
                            Photo.id < c_photo_id
                        )
                    )
                )
            else:
                c_photo_sort = float(c_photo_sort_str)
                query = query.filter(
                    or_(
                        Exhibition.sort_order < c_exh_order,
                        and_(
                            Exhibition.sort_order == c_exh_order,
                            Photo.sort_key < c_photo_sort
                        ),
                        and_(
                            Exhibition.sort_order == c_exh_order,
                            Photo.sort_key == c_photo_sort,
                            Photo.id < c_photo_id
                        ),
                        and_(
                            Exhibition.sort_order == c_exh_order,
                            Photo.sort_key.is_(None)
                        )
                    )
                )
        except Exception:
            raise HTTPException(status_code=422, detail="Invalid cursor format")

    query = query.order_by(
        Exhibition.sort_order.desc(),
        Photo.sort_key.desc().nulls_last(),
        Photo.id.desc(),
    )
    
    rows = query.limit(limit + 1).all()
    items = []
    
    for photo, exhibition in rows[:limit]:
        items.append(
            {
                "exhibition_slug": exhibition.slug,
                "exhibition_title_ko": exhibition.title_ko,
                "exhibition_title_en": exhibition.title_en,
                "photo": serialize_photo(photo),
            }
        )
        
    next_cursor = None
    if len(rows) > limit:
        last_photo, last_exh = rows[limit - 1]
        p_sort = f"{last_photo.sort_key}" if last_photo.sort_key is not None else "none"
        next_cursor = f"{last_exh.sort_order}_{p_sort}_{last_photo.id}"

    return FeedResponse(items=items, next_cursor=next_cursor)


def _exhibition_summaries(db: Session, active_only: bool) -> list[dict]:
    cover = aliased(Photo)
    query = db.query(Exhibition, cover).outerjoin(
        cover,
        and_(
            cover.id == Exhibition.cover_photo_id,
            cover.exhibition_id == Exhibition.id,
            or_(cover.thumb_path.is_not(None), cover.webp_path.is_not(None)),
        ),
    )
    if active_only:
        query = query.filter(Exhibition.status == ExhibitionStatus.ACTIVE)
    else:
        query = query.filter(Exhibition.status != ExhibitionStatus.HIDDEN)
    rows = query.order_by(Exhibition.sort_order.desc(), Exhibition.created_at.desc()).all()

    covers = {exhibition.id: photo for exhibition, photo in rows if photo is not None}
    missing_ids = [exhibition.id for exhibition, photo in rows if photo is None]
    if missing_ids:
        ranked = (
            select(
                Photo.id.label("photo_id"),
                func.row_number().over(
                    partition_by=Photo.exhibition_id,
                    order_by=(func.coalesce(Photo.sort_key, Photo.id), Photo.id),
                ).label("position"),
            )
            .where(
                Photo.exhibition_id.in_(missing_ids),
                or_(Photo.thumb_path.is_not(None), Photo.webp_path.is_not(None)),
            )
            .subquery()
        )
        fallback_photos = (
            db.query(Photo)
            .join(ranked, Photo.id == ranked.c.photo_id)
            .filter(ranked.c.position == 1)
            .all()
        )
        covers.update({photo.exhibition_id: photo for photo in fallback_photos})

    return [
        {**serialize_exhibition(exhibition, include_photos=False),
         "cover_photo": serialize_photo(covers[exhibition.id]) if exhibition.id in covers else None}
        for exhibition, _ in rows
    ]


@router.get("/exhibitions/active", response_model=list[ExhibitionSummaryRead])
@limiter.limit("60/minute")
def active_exhibitions(request: Request, db: Session = Depends(get_db)):
    return _exhibition_summaries(db, active_only=True)


@router.get("/exhibitions", response_model=list[ExhibitionSummaryRead])
@limiter.limit("60/minute")
def public_exhibitions(request: Request, db: Session = Depends(get_db)):
    return _exhibition_summaries(db, active_only=False)


def _get_public_exhibition(db: Session, slug: str) -> Exhibition:
    exhibition = (
        db.query(Exhibition)
        .options(selectinload(Exhibition.photos))
        .filter(Exhibition.slug == slug, Exhibition.status != ExhibitionStatus.HIDDEN)
        .first()
    )
    if not exhibition:
        raise HTTPException(status_code=404, detail="Exhibition not found")
    return exhibition


@router.get("/exhibitions/{slug}", response_model=ExhibitionRead)
@limiter.limit("60/minute")
def exhibition_detail(request: Request, slug: str, db: Session = Depends(get_db)):
    exhibition = _get_public_exhibition(db, slug)
    return serialize_exhibition(exhibition)


@router.get("/exhibitions/{slug}/og", response_model=OgResponse)
@limiter.limit("60/minute")
def exhibition_og(request: Request, slug: str, db: Session = Depends(get_db)):
    # Also renders every /exhibitions/{slug} share page: look up only the two image paths
    # it needs instead of loading the exhibition's whole photo list (and its locations).
    exhibition = (
        db.query(Exhibition)
        .options(lazyload(Exhibition.locations))
        .filter(Exhibition.slug == slug, Exhibition.status != ExhibitionStatus.HIDDEN)
        .first()
    )
    if not exhibition:
        raise HTTPException(status_code=404, detail="Exhibition not found")

    cover_image = None
    if exhibition.cover_photo_id:
        cover_webp_path = (
            db.query(Photo.webp_path)
            .filter(Photo.id == exhibition.cover_photo_id, Photo.exhibition_id == exhibition.id)
            .scalar()
        )
        if cover_webp_path:
            cover_image = media_url(cover_webp_path)

    if cover_image:
        first_image = cover_image
    else:
        # Same pick as iterating exhibition.photos (loaded in id order): first non-empty webp.
        first_webp_path = (
            db.query(Photo.webp_path)
            .filter(Photo.exhibition_id == exhibition.id, Photo.webp_path != "")
            .order_by(Photo.id)
            .limit(1)
            .scalar()
        )
        first_image = media_url(first_webp_path)
    settings = get_settings()

    # Cache-busting: updated_at 타임스탬프를 쿼리 파라미터로 추가하여
    # 커버 변경 시 소셜 플랫폼이 새 이미지를 가져가도록 함
    cache_buster = ""
    if exhibition.updated_at:
        cache_buster = f"?v={int(exhibition.updated_at.timestamp())}"

    if first_image:
        image_url = f"{settings.app_base_url}{first_image}{cache_buster}"
    else:
        image_url = f"{settings.app_base_url}/opengraph.jpg"

    return OgResponse(
        title=f"{exhibition.title_ko} | c2gno",
        description=exhibition.description_ko or exhibition.description_en or exhibition.title_en,
        image_url=image_url,
        url=f"{settings.app_base_url}/exhibitions/{exhibition.slug}",
    )


@router.get("/config")
@limiter.limit("60/minute")
def public_config(request: Request):
    settings = get_settings()
    return {"ga4_measurement_id": settings.ga4_measurement_id}
