from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


settings = get_settings()
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
    future=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def db_context():
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db() -> None:
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    # Auto-migrate SQLite schema for exhibitions
    from sqlalchemy import text
    try:
        with engine.begin() as conn:
            # Check if column exists by trying to add it
            try: conn.execute(text("ALTER TABLE exhibitions ADD COLUMN country_id VARCHAR(3)"))
            except Exception: pass
            
            try: conn.execute(text("ALTER TABLE exhibitions ADD COLUMN city_ko VARCHAR"))
            except Exception: pass
            
            try: conn.execute(text("ALTER TABLE exhibitions ADD COLUMN city_en VARCHAR"))
            except Exception: pass
            
            try: conn.execute(text("ALTER TABLE exhibitions ADD COLUMN latitude FLOAT"))
            except Exception: pass
            
            try: conn.execute(text("ALTER TABLE exhibitions ADD COLUMN longitude FLOAT"))
            except Exception: pass
    except Exception:
        pass
