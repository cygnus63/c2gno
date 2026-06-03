from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import case
from sqlalchemy.orm import Session, selectinload

from ..config import get_settings
from ..database import get_db
from ..models import Exhibition, ExhibitionStatus, Photo, ProcessingStatus
from ..schemas import ExhibitionRead, FeedResponse, OgResponse
from ..services import serialize_exhibition, serialize_photo
from ..storage import media_url

router = APIRouter(prefix="/api/public", tags=["public"])

@router.get("/feed", response_model=FeedResponse)
def ended_feed(
    cursor: int | None = Query(default=None),  # offset-based cursor
    limit: int = Query(default=12, le=40),
    db: Session = Depends(get_db),
):
    offset = cursor or 0
    query = (
        db.query(Photo, Exhibition)
        .join(Exhibition, Photo.exhibition_id == Exhibition.id)
        .filter(
            Exhibition.show_in_gallery == True,
            Exhibition.status != ExhibitionStatus.HIDDEN,
            Photo.processing_status == ProcessingStatus.READY,
        )
        .order_by(
            Exhibition.sort_order.desc(),
            Photo.sort_key.desc().nulls_last(),
            Photo.id.desc(),
        )
    )
    rows = query.offset(offset).limit(limit + 1).all()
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
    next_cursor = offset + limit if len(rows) > limit else None
    return {"items": items, "next_cursor": next_cursor}


@router.get("/exhibitions/active", response_model=list[ExhibitionRead])
def active_exhibitions(db: Session = Depends(get_db)):
    exhibitions = (
        db.query(Exhibition)
        .options(selectinload(Exhibition.photos))
        .filter(Exhibition.status == ExhibitionStatus.ACTIVE)
        .order_by(Exhibition.sort_order.desc(), Exhibition.created_at.desc())
        .all()
    )
    return [serialize_exhibition(exhibition) for exhibition in exhibitions]


@router.get("/exhibitions", response_model=list[ExhibitionRead])
def public_exhibitions(db: Session = Depends(get_db)):
    exhibitions = (
        db.query(Exhibition)
        .options(selectinload(Exhibition.photos))
        .filter(Exhibition.status != ExhibitionStatus.HIDDEN)
        .order_by(Exhibition.sort_order.desc(), Exhibition.created_at.desc())
        .all()
    )
    return [serialize_exhibition(exhibition) for exhibition in exhibitions]


@router.get("/exhibitions/{slug}", response_model=ExhibitionRead)
def exhibition_detail(slug: str, db: Session = Depends(get_db)):
    exhibition = (
        db.query(Exhibition)
        .options(selectinload(Exhibition.photos))
        .filter(Exhibition.slug == slug, Exhibition.status != ExhibitionStatus.HIDDEN)
        .first()
    )
    if not exhibition:
        raise HTTPException(status_code=404, detail="Exhibition not found")
    return serialize_exhibition(exhibition)


@router.get("/exhibitions/{slug}/og", response_model=OgResponse)
def exhibition_og(slug: str, db: Session = Depends(get_db)):
    exhibition = (
        db.query(Exhibition)
        .options(selectinload(Exhibition.photos))
        .filter(Exhibition.slug == slug, Exhibition.status != ExhibitionStatus.HIDDEN)
        .first()
    )
    if not exhibition:
        raise HTTPException(status_code=404, detail="Exhibition not found")

    cover_image = None
    if exhibition.cover_photo_id:
        cover_photo = next((p for p in exhibition.photos if p.id == exhibition.cover_photo_id), None)
        if cover_photo and cover_photo.webp_path:
            cover_image = media_url(cover_photo.webp_path)
            
    first_image = cover_image or next((media_url(photo.webp_path) for photo in exhibition.photos if photo.webp_path), None)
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
def public_config():
    settings = get_settings()
    return {"ga4_measurement_id": settings.ga4_measurement_id}


def render_exhibition_html(slug: str, request: Request) -> HTMLResponse:
    db = next(get_db())
    try:
        og = exhibition_og(slug, db)
    finally:
        db.close()
    settings = get_settings()
    image_tag = (
        f'<meta property="og:image" content="{og.image_url}" />'
        if og.image_url
        else ""
    )
    html = f"""<!DOCTYPE html>
<html lang="ko">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, minimum-scale=1.0, user-scalable=no, viewport-fit=cover" />
    <title>{og.title}</title>
    <meta name="description" content="{og.description}" />
    <meta property="og:title" content="{og.title}" />
    <meta property="og:description" content="{og.description}" />
    <meta property="og:url" content="{og.url}" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:image" content="{og.image_url}" />
    <link rel="icon" href="/favicon.ico" sizes="any" />
    <link rel="apple-touch-icon" href="/apple-touch-icon.png" />
    {image_tag}
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/fonts-archive/Paperlogy/Paperlogy.css" type="text/css" />
    <link rel="stylesheet" href="/styles.css" />
  </head>
  <body data-page="exhibition" data-slug="{slug}" data-ga4="{settings.ga4_measurement_id}">
    <div id="visitor-app"></div>
    <script type="module" src="/exhibition.js"></script>
  </body>
</html>"""
    return HTMLResponse(
        content=html,
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
        },
    )
