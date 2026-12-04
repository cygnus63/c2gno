from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload, Session

from ...core.database import get_db
from ...core.deps import get_current_admin
from ...models import Admin, Exhibition, ExhibitionLocation, ExhibitionStatus, Photo, ProcessingStatus, utcnow_naive
from ...schemas import (
    ExhibitionCreate,
    ExhibitionOrderUpdate,
    ExhibitionRead,
    ExhibitionReorder,
    ExhibitionStatusUpdate,
    ExhibitionUpdate,
)
from ...services.exhibitions import get_exhibition_with_photos
from ...services.geocoding import get_korean_city_name
from ...services.photos import delete_photo_assets
from ...services.serializers import serialize_exhibition


router = APIRouter()


LOCATION_FIELDS = ("country_id", "city_ko", "city_en", "latitude", "longitude")


def _location_values(source: Exhibition | ExhibitionLocation | None) -> dict:
    return {field: getattr(source, field, None) for field in LOCATION_FIELDS}


async def _build_locations(locations_data: list[dict]) -> list[ExhibitionLocation]:
    locations = []
    for index, data in enumerate(locations_data):
        if data.get("city_en") and not data.get("city_ko"):
            ko_name = await get_korean_city_name(data["city_en"])
            if ko_name:
                data["city_ko"] = ko_name
        locations.append(ExhibitionLocation(**{**data, "sort_order": index}))
    return locations


def _set_primary_location(exhibition: Exhibition, location: ExhibitionLocation | None) -> None:
    for field, value in _location_values(location).items():
        setattr(exhibition, field, value)


def _sync_legacy_location(exhibition: Exhibition) -> None:
    """Keep the first location consistent with the legacy scalar API fields."""
    if exhibition.locations:
        for field, value in _location_values(exhibition).items():
            setattr(exhibition.locations[0], field, value)
    elif exhibition.country_id or exhibition.city_en or exhibition.city_ko:
        exhibition.locations = [ExhibitionLocation(**_location_values(exhibition), sort_order=0)]


@router.get("/exhibitions", response_model=list[ExhibitionRead])
def list_exhibitions(
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibitions = (
        db.query(Exhibition)
        .options(selectinload(Exhibition.photos))
        .order_by(Exhibition.sort_order.desc(), Exhibition.created_at.desc())
        .all()
    )
    return [serialize_exhibition(exhibition) for exhibition in exhibitions]


@router.post("/exhibitions", response_model=ExhibitionRead, status_code=status.HTTP_201_CREATED)
async def create_exhibition(
    payload: ExhibitionCreate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    data = payload.model_dump()
    locations_data = data.pop("locations", None)
    # sort_order가 명시되지 않았으면 현재 최대값 + 1로 자동 계산
    if "sort_order" not in payload.model_fields_set:
        max_order = db.query(func.coalesce(func.max(Exhibition.sort_order), 0)).scalar()
        data["sort_order"] = max_order + 1

    loc_objs = await _build_locations(locations_data or [])
    if loc_objs:
        data.update(_location_values(loc_objs[0]))
    elif data.get("city_en") and not data.get("city_ko"):
        ko_name = await get_korean_city_name(data["city_en"])
        if ko_name:
            data["city_ko"] = ko_name

    exhibition = Exhibition(**data)
    if loc_objs:
        exhibition.locations = loc_objs
    else:
        _sync_legacy_location(exhibition)

    db.add(exhibition)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Slug already exists") from exc
    db.refresh(exhibition)
    return serialize_exhibition(exhibition)


@router.get("/exhibitions/{exhibition_id}", response_model=ExhibitionRead)
def get_exhibition(
    exhibition_id: int,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibition = get_exhibition_with_photos(db, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")
    return serialize_exhibition(exhibition)


@router.patch("/exhibitions/reorder", response_model=list[ExhibitionRead])
def reorder_exhibitions(
    payload: ExhibitionReorder,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibitions = db.query(Exhibition).filter(Exhibition.id.in_(payload.exhibition_ids)).all()
    exhibition_map = {ex.id: ex for ex in exhibitions}
    if len(exhibition_map) != len(payload.exhibition_ids):
        raise HTTPException(status_code=404, detail="Exhibition not found")

    if not payload.exhibition_ids:
        return []

    # Replace the selected slots while preserving all unselected exhibitions.
    all_exhibitions = db.query(Exhibition).order_by(
        Exhibition.sort_order.desc(), Exhibition.created_at.desc(), Exhibition.id.desc()
    ).all()
    requested = iter(payload.exhibition_ids)
    ordered = [exhibition_map[next(requested)] if ex.id in exhibition_map else ex
               for ex in all_exhibitions]
    for index, exhibition in enumerate(ordered):
        exhibition.sort_order = len(ordered) - index

    db.commit()
    return [serialize_exhibition(exhibition_map[ex_id]) for ex_id in payload.exhibition_ids]


@router.patch("/exhibitions/{exhibition_id}", response_model=ExhibitionRead)
async def update_exhibition(
    exhibition_id: int,
    payload: ExhibitionUpdate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibition = db.get(Exhibition, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")

    previous_status = exhibition.status
    dump = payload.model_dump(exclude_unset=True)
    if dump.get("cover_photo_id") is not None:
        cover = db.get(Photo, dump["cover_photo_id"])
        if not cover or cover.exhibition_id != exhibition_id or cover.processing_status != ProcessingStatus.READY:
            raise HTTPException(status_code=422, detail="Cover must be a ready photo belonging to this exhibition")
    locations_data = dump.pop("locations", None)

    for field, value in dump.items():
        setattr(exhibition, field, value)

    if locations_data is not None:
        exhibition.locations.clear()
        exhibition.locations = await _build_locations(locations_data)
        _set_primary_location(exhibition, exhibition.locations[0] if exhibition.locations else None)
    elif any(field in dump for field in LOCATION_FIELDS):
        if exhibition.city_en and not exhibition.city_ko and ("city_en" in dump or "city_ko" in dump):
            ko_name = await get_korean_city_name(exhibition.city_en)
            if ko_name:
                exhibition.city_ko = ko_name
        _sync_legacy_location(exhibition)

    if previous_status != exhibition.status and exhibition.status != ExhibitionStatus.HIDDEN and exhibition.published_at is None:
        exhibition.published_at = utcnow_naive()

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Slug already exists") from exc

    exhibition = get_exhibition_with_photos(db, exhibition_id)
    return serialize_exhibition(exhibition)


@router.patch("/exhibitions/{exhibition_id}/status", response_model=ExhibitionRead)
def update_exhibition_status(
    exhibition_id: int,
    payload: ExhibitionStatusUpdate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibition = db.get(Exhibition, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")
    previous_status = exhibition.status
    exhibition.status = payload.status
    if previous_status != payload.status and payload.status != ExhibitionStatus.HIDDEN and exhibition.published_at is None:
        exhibition.published_at = utcnow_naive()
    db.commit()
    db.refresh(exhibition)
    return serialize_exhibition(exhibition)


@router.patch("/exhibitions/{exhibition_id}/order", response_model=ExhibitionRead)
def update_exhibition_order(
    exhibition_id: int,
    payload: ExhibitionOrderUpdate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibition = db.get(Exhibition, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")
    exhibition.sort_order = payload.sort_order
    db.commit()
    db.refresh(exhibition)
    return serialize_exhibition(exhibition)


@router.delete("/exhibitions/{exhibition_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_exhibition(
    exhibition_id: int,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibition = get_exhibition_with_photos(db, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")

    for photo in exhibition.photos:
        delete_photo_assets(photo)
    db.delete(exhibition)
    db.commit()
