from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ...core.database import get_db
from ...core.deps import get_current_admin
from ...models import Admin, Exhibition
from ...schemas import (
    ExhibitionCreate,
    ExhibitionOrderUpdate,
    ExhibitionRead,
    ExhibitionReorder,
    ExhibitionStatusUpdate,
    ExhibitionUpdate,
)
from ...services.exhibitions import get_exhibition_with_photos, stamp_published_at
from ...services.photos import delete_photo_assets
from ...services.serializers import serialize_exhibition

router = APIRouter()


def _get_exhibition_or_404(db: Session, exhibition_id: int) -> Exhibition:
    exhibition = db.get(Exhibition, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibition not found")
    return exhibition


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
def create_exhibition(
    payload: ExhibitionCreate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    data = payload.model_dump()
    # sort_order가 명시되지 않았으면 현재 최대값 + 1로 자동 계산
    if not payload.model_fields_set or "sort_order" not in payload.model_fields_set:
        max_order = db.query(func.coalesce(func.max(Exhibition.sort_order), 0)).scalar()
        data["sort_order"] = max_order + 1
    exhibition = Exhibition(**data)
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


# NOTE: must stay registered before PATCH /exhibitions/{exhibition_id}
@router.patch("/exhibitions/reorder", response_model=list[ExhibitionRead])
def reorder_exhibitions(
    payload: ExhibitionReorder,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibitions = db.query(Exhibition).filter(Exhibition.id.in_(payload.exhibition_ids)).all()
    exhibition_map = {ex.id: ex for ex in exhibitions}

    current_orders = sorted([ex.sort_order for ex in exhibitions if ex.sort_order is not None], reverse=True)
    while len(current_orders) < len(exhibitions):
        current_orders.append(0)

    for idx, ex_id in enumerate(payload.exhibition_ids):
        if ex_id in exhibition_map:
            exhibition_map[ex_id].sort_order = current_orders[idx]

    db.commit()
    return [serialize_exhibition(exhibition_map[ex_id]) for ex_id in payload.exhibition_ids if ex_id in exhibition_map]

@router.patch("/exhibitions/{exhibition_id}", response_model=ExhibitionRead)
def update_exhibition(
    exhibition_id: int,
    payload: ExhibitionUpdate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    exhibition = _get_exhibition_or_404(db, exhibition_id)

    previous_status = exhibition.status
    # Only apply fields that were explicitly provided (not None)
    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(exhibition, field, value)
    stamp_published_at(exhibition, previous_status)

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
    exhibition = _get_exhibition_or_404(db, exhibition_id)
    previous_status = exhibition.status
    exhibition.status = payload.status
    stamp_published_at(exhibition, previous_status)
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
    exhibition = _get_exhibition_or_404(db, exhibition_id)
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
