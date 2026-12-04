from __future__ import annotations

from ..core.config import get_settings
from ..core.database import db_context
from ..core.security import hash_password
from ..models import Admin


def seed_admin() -> None:
    settings = get_settings()
    settings.db_file_path.parent.mkdir(parents=True, exist_ok=True)
    with db_context() as db:
        existing = db.query(Admin).filter(Admin.email == settings.admin_email).first()
        if existing:
            return
        admin = Admin(
            email=settings.admin_email,
            password_hash=hash_password(settings.admin_password),
            is_active=True,
        )
        db.add(admin)
