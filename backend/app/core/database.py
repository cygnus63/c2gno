from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings
from .maintenance import data_lease


class Base(DeclarativeBase):
    pass


settings = get_settings()
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
    future=True,
)
class GuardedSession(Session):
    def __init__(self, *args, **kwargs):
        self._lease = data_lease()
        self._lease.__enter__()
        try:
            super().__init__(*args, close_resets_only=False, **kwargs)
        except BaseException:
            self._lease.__exit__(None, None, None)
            self._lease = None
            raise

    def close(self):
        try:
            super().close()
        finally:
            if self._lease is not None:
                self._lease.__exit__(None, None, None)
                self._lease = None


SessionLocal = sessionmaker(bind=engine, class_=GuardedSession, autoflush=False, autocommit=False, future=True)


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


@data_lease()
def init_db() -> None:
    from .. import models  # noqa: F401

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
            # create_all does not add indexes to tables that already exist.
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_photos_webp_path ON photos (webp_path)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_photos_thumb_path ON photos (thumb_path)"))
            for col_def in columns_to_add:
                col_name = col_def.split()[0]
                try:
                    conn.execute(text(f"ALTER TABLE exhibitions ADD COLUMN {col_def}"))
                    logger.info("Added column exhibitions.%s", col_name)
                except Exception:
                    pass  # Column already exists

            # Auto-migrate legacy exhibition locations to exhibition_locations table
            try:
                legacy_rows = conn.execute(text("""
                    SELECT id, country_id, city_ko, city_en, latitude, longitude
                    FROM exhibitions
                    WHERE (country_id IS NOT NULL OR city_en IS NOT NULL OR city_ko IS NOT NULL)
                      AND id NOT IN (SELECT exhibition_id FROM exhibition_locations)
                """)).fetchall()
                for row in legacy_rows:
                    conn.execute(
                        text("""
                            INSERT INTO exhibition_locations (exhibition_id, country_id, city_ko, city_en, latitude, longitude, sort_order)
                            VALUES (:ex_id, :country_id, :city_ko, :city_en, :latitude, :longitude, 0)
                        """),
                        {
                            "ex_id": row[0],
                            "country_id": row[1],
                            "city_ko": row[2],
                            "city_en": row[3],
                            "latitude": row[4],
                            "longitude": row[5],
                        },
                    )
                if legacy_rows:
                    logger.info("Migrated %d legacy exhibition locations to exhibition_locations table.", len(legacy_rows))
            except Exception as e:
                logger.warning("Legacy locations data migration failed: %s", e)
    except Exception as e:
        logger.warning("Schema migration check failed: %s", e)
