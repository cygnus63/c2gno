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
    import logging
    logger = logging.getLogger(__name__)
    from sqlalchemy import text
    columns_to_add = [
        "country_id VARCHAR(3)",
        "city_ko VARCHAR",
        "city_en VARCHAR",
        "latitude FLOAT",
        "longitude FLOAT",
    ]
    try:
        with engine.begin() as conn:
            for col_def in columns_to_add:
                col_name = col_def.split()[0]
                try:
                    conn.execute(text(f"ALTER TABLE exhibitions ADD COLUMN {col_def}"))
                    logger.info("Added column exhibitions.%s", col_name)
                except Exception:
                    pass  # Column already exists
    except Exception as e:
        logger.warning("Schema migration check failed: %s", e)
