from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.deps import get_current_admin
from ...core.limiter import limiter
from ...models import Admin, SiteContent
from ...schemas import SiteContentItem, SiteContentRead, SiteContentUpdate, SystemSettingsUpdate
from ...services.scheduler import configure_scheduler, load_scheduler_config


router = APIRouter()


def _content_response(rows: list[SiteContent]) -> SiteContentRead:
    return SiteContentRead(
        items=[
            SiteContentItem(key=row.key, value_ko=row.value_ko, value_en=row.value_en)
            for row in rows
        ]
    )


@router.get("/content/public", response_model=SiteContentRead)
@limiter.limit("60/minute")
def get_content_public(request: Request, db: Session = Depends(get_db)):
    """Public endpoint — no auth required — for visitor pages to load site copy."""
    rows = db.query(SiteContent).filter(~SiteContent.key.startswith("system.")).order_by(SiteContent.key).all()
    return _content_response(rows)


@router.get("/content", response_model=SiteContentRead)
def get_content(
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    rows = db.query(SiteContent).order_by(SiteContent.key).all()
    return _content_response(rows)


@router.patch("/content/system", response_model=SiteContentRead)
def update_system_settings(
    payload: SystemSettingsUpdate,
    request: Request,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    rows = db.query(SiteContent).filter(SiteContent.key.in_(payload.items)).all()
    rows_by_key = {row.key: row for row in rows}
    missing = set(payload.items) - set(rows_by_key)
    if missing:
        raise HTTPException(status_code=404, detail=f"Content key not found: {sorted(missing)[0]}")

    try:
        for key, value in payload.items.items():
            row = rows_by_key[key]
            row.value_ko = value
            row.value_en = value
        db.flush()
        if hasattr(request.app.state, "scheduler"):
            configure_scheduler(request.app.state.scheduler, load_scheduler_config(db))
        db.commit()
    except Exception:
        db.rollback()
        raise

    updated = [rows_by_key[key] for key in payload.items]
    return _content_response(updated)


@router.patch("/content", response_model=SiteContentItem)
def update_content(
    payload: SiteContentUpdate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    row = db.query(SiteContent).filter(SiteContent.key == payload.key).first()
    if not row:
        raise HTTPException(status_code=404, detail="Content key not found")
    if row.key.startswith("system."):
        raise HTTPException(status_code=400, detail="System settings must be updated together")
    if payload.value_ko is not None:
        row.value_ko = payload.value_ko
    if payload.value_en is not None:
        row.value_en = payload.value_en
    db.commit()
    db.refresh(row)
    return SiteContentItem(key=row.key, value_ko=row.value_ko, value_en=row.value_en)
