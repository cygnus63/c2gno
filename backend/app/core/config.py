from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


@dataclass
class Settings:
    app_name: str
    jwt_secret: str
    jwt_algorithm: str
    admin_email: str
    admin_password: str
    database_url: str
    nas_photo_root: Path
    app_base_url: str
    cors_origins: str
    ga4_measurement_id: str
    environment: str
    telegram_bot_token: str
    telegram_chat_id: str
    nominatim_contact: str

    @property
    def db_file_path(self) -> Path:
        if self.database_url.startswith("sqlite:///"):
            return Path(self.database_url.replace("sqlite:///", "", 1)).resolve()
        raise ValueError("Only sqlite URLs are supported in this application.")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    database_path = Path(os.getenv("DATABASE_PATH", "data/sqlite/app.db"))
    return Settings(
        app_name=os.getenv("APP_NAME", "c2gno-photo-portfolio"),
        jwt_secret=os.environ["JWT_SECRET"],
        jwt_algorithm=os.getenv("JWT_ALGORITHM", "HS256"),
        admin_email=os.environ["ADMIN_EMAIL"],
        admin_password=os.environ["ADMIN_PASSWORD"],
        database_url=os.getenv("DATABASE_URL", f"sqlite:///{database_path}"),
        nas_photo_root=Path(os.getenv("NAS_PHOTO_ROOT", "storage")).resolve(),
        app_base_url=os.getenv("APP_BASE_URL", "http://localhost"),
        cors_origins=os.getenv("CORS_ORIGINS", "http://localhost,http://localhost:8000,http://127.0.0.1,http://127.0.0.1:8000"),
        ga4_measurement_id=os.getenv("GA4_MEASUREMENT_ID", ""),
        environment=os.getenv("ENVIRONMENT", "production"),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", ""),
        nominatim_contact=os.getenv("NOMINATIM_CONTACT", ""),
    )
