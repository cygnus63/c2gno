from __future__ import annotations

from datetime import datetime, UTC

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ...core.database import get_db
from ...core.deps import get_current_admin, request_token
from ...core.limiter import get_client_ip, limiter
from ...core.security import create_access_token, decode_access_token, token_hash, verify_password
from ...models import Admin, RevokedToken, utcnow_naive
from ...schemas import AdminIdentity, LoginRequest, TokenResponse
from ...services.telegram import send_login_alert


router = APIRouter()


def _cookie_secure() -> bool:
    return get_settings().environment != "development"


@router.post("/auth/login", response_model=TokenResponse)
@limiter.limit("5/minute")
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    admin = db.query(Admin).filter(Admin.email == payload.email).first()

    if not admin or not admin.is_active or not verify_password(payload.password, admin.password_hash):
        background_tasks.add_task(send_login_alert, payload.email, False, ip)
        return JSONResponse(status_code=status.HTTP_401_UNAUTHORIZED, content={"detail": "Invalid credentials"}, background=background_tasks)

    admin.last_login_at = utcnow_naive()
    db.commit()

    background_tasks.add_task(send_login_alert, payload.email, True, ip)
    token = create_access_token(admin.email)
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=_cookie_secure(),
        samesite="lax",
        max_age=8 * 60 * 60,
    )
    # JavaScript cannot inspect the HttpOnly access token. This non-sensitive
    # companion cookie lets the UI avoid probing /me when no session exists.
    response.set_cookie(
        key="access_token_present",
        value="1",
        httponly=False,
        secure=_cookie_secure(),
        samesite="lax",
        max_age=8 * 60 * 60,
    )
    return TokenResponse(access_token=token)


@router.post("/auth/logout")
async def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request_token(request)
    if token:
        try:
            payload = decode_access_token(token)
        except Exception:
            payload = None
        if payload:
            now = utcnow_naive()
            db.query(RevokedToken).filter(RevokedToken.expires_at < now).delete()
            # INSERT OR IGNORE keeps concurrent double-click logout idempotent.
            from sqlalchemy.dialects.sqlite import insert
            db.execute(insert(RevokedToken).values(
                token_hash=token_hash(token),
                expires_at=datetime.fromtimestamp(payload["exp"], UTC).replace(tzinfo=None),
            ).on_conflict_do_nothing())
            db.commit()
    response.delete_cookie(key="access_token", secure=_cookie_secure(), httponly=True, samesite="lax")
    response.delete_cookie(key="access_token_present", secure=_cookie_secure(), httponly=False, samesite="lax")
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=AdminIdentity)
def me(admin: Admin = Depends(get_current_admin)):
    return AdminIdentity(id=admin.id, email=admin.email)
