from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.deps import get_current_admin
from ...core.http import get_client_ip
from ...core.security import create_access_token, verify_password
from ...models import Admin, utcnow_naive
from ...schemas import AdminIdentity, LoginRequest, TokenResponse
from ...services.telegram import send_login_alert

router = APIRouter()


@router.post("/auth/login", response_model=TokenResponse)
async def login(payload: LoginRequest, request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    ip = get_client_ip(request)
    admin = db.query(Admin).filter(Admin.email == payload.email).first()
    
    if not admin or not admin.is_active or not verify_password(payload.password, admin.password_hash):
        background_tasks.add_task(send_login_alert, payload.email, False, ip)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        
    admin.last_login_at = utcnow_naive()
    db.commit()
    
    background_tasks.add_task(send_login_alert, payload.email, True, ip)
    return TokenResponse(access_token=create_access_token(admin.email))


@router.get("/me", response_model=AdminIdentity)
def me(admin: Admin = Depends(get_current_admin)):
    return AdminIdentity(id=admin.id, email=admin.email)
