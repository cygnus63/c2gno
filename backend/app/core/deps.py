from __future__ import annotations

from fastapi import Depends, HTTPException, status, Request
from sqlalchemy.orm import Session

from .security import decode_access_token, token_hash
from .database import get_db
from ..models import Admin, RevokedToken


def request_token(request: Request) -> str | None:
    token = request.cookies.get("access_token")
    if token:
        return token
    scheme, _, credentials = request.headers.get("Authorization", "").partition(" ")
    return credentials.strip() if scheme.lower() == "bearer" else None


def get_current_admin(
    request: Request,
    db: Session = Depends(get_db),
) -> Admin:
    token = request_token(request)
            
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")

    try:
        payload = decode_access_token(token)
        if db.get(RevokedToken, token_hash(token)):
            raise ValueError("Revoked token")
    except Exception as exc:  # pragma: no cover - mapped to auth failure
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc

    admin = db.query(Admin).filter(Admin.email == payload.get("sub")).first()
    if not admin or not admin.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
    return admin
