from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.deps import get_current_admin
from ...models import Admin, SiteContent
from ...schemas import SiteContentItem, SiteContentRead, SiteContentUpdate
from ...services.site_content import list_content_items, to_content_item

router = APIRouter()


# NOTE: public (no auth) despite the /api/admin prefix — URL kept for compatibility.
@router.get("/content/public", response_model=SiteContentRead)
def get_content_public(db: Session = Depends(get_db)):
    """Public endpoint — no auth required — for visitor pages to load site copy."""
    return SiteContentRead(items=list_content_items(db))


@router.get("/content", response_model=SiteContentRead)
def get_content(
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return SiteContentRead(items=list_content_items(db))


@router.patch("/content", response_model=SiteContentItem)
def update_content(
    payload: SiteContentUpdate,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    row = db.query(SiteContent).filter(SiteContent.key == payload.key).first()
    if not row:
        raise HTTPException(status_code=404, detail="Content key not found")
    if payload.value_ko is not None:
        row.value_ko = payload.value_ko
    if payload.value_en is not None:
        row.value_en = payload.value_en
    db.commit()
    db.refresh(row)
    return to_content_item(row)
