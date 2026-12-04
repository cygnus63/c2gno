from __future__ import annotations

import datetime
from contextlib import closing
import hashlib
import json
import os
import shutil
import sqlite3
from stat import S_ISREG
import tarfile
import tempfile
import threading
from pathlib import Path

from fastapi import HTTPException

from ..core.config import get_settings
from ..core.maintenance import data_lease

# Serialize backup creation in this worker; file leases coordinate restoration across workers.
_backup_lock = threading.Lock()

# Global state to track backup progress
_backup_status = {
    "state": "idle", # "idle", "running", "completed", "skipped", "error"
    "message": "",
    "progress": 0
}

def set_backup_status(state: str, message: str, progress: int):
    global _backup_status
    _backup_status["state"] = state
    _backup_status["message"] = message
    _backup_status["progress"] = progress

def get_backup_status() -> dict:
    global _backup_status
    return _backup_status

def get_backups_dir() -> Path:
    settings = get_settings()
    backup_dir = settings.db_file_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    return backup_dir

def get_db_fingerprint(db_path: Path) -> str:
    """Hash a consistent SQLite snapshot, including committed WAL changes."""
    if not db_path.exists():
        return "missing"
    # data_version is connection-local and cannot be compared across new
    # connections. A disk snapshot also avoids loading the full DB into RAM.
    with tempfile.TemporaryDirectory() as directory:
        snapshot = Path(directory) / "snapshot.db"
        uri = db_path.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as source:
            with closing(sqlite3.connect(snapshot)) as destination:
                source.backup(destination)
        with snapshot.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()

def get_current_state_fingerprint(settings) -> str:
    """시스템의 현재 상태(DB, Storage)에 대한 고유 지문을 생성합니다."""
    db_info = get_db_fingerprint(settings.db_file_path)

    # 2. Storage info
    storage_path = settings.nas_photo_root
    if storage_path.exists():
        # One stat per entry and a counter (not a list of every path) — storage can hold many files.
        file_count = 0
        max_mtime = 0.0
        total_size = 0
        for f in storage_path.rglob("*"):
            try:
                stat = f.stat()
            except OSError:
                continue
            if not S_ISREG(stat.st_mode):
                continue
            file_count += 1
            total_size += stat.st_size
            if stat.st_mtime > max_mtime:
                max_mtime = stat.st_mtime
        storage_info = f"{file_count}_{total_size}_{max_mtime}"
    else:
        storage_info = "no_storage"

    return hashlib.md5(f"{db_info}|{storage_info}".encode('utf-8')).hexdigest()

def _cleanup_old_backups(backup_dir: Path, keep_count: int = 10):
    """최신 N개의 백업만 보존하고 나머지는 삭제합니다."""
    files = list(backup_dir.glob("c2gno_backup_*.tar.gz"))
    if len(files) <= keep_count:
        return
        
    files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    
    for file_path in files[keep_count:]:
        try:
            file_path.unlink()
        except Exception:
            pass

@data_lease()
def create_backup(is_manual: bool = False) -> str:
    if not _backup_lock.acquire(blocking=False):
        set_backup_status("error", "다른 백업/복원 작업이 이미 진행 중입니다.", 0)
        raise Exception("Backup is already running.")

    try:
        settings = get_settings()
        if not settings.db_file_path.is_file():
            raise FileNotFoundError("Configured database does not exist")
        backup_dir = get_backups_dir()
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        backup_name = f"c2gno_backup_{timestamp}"
        final_archive_path = backup_dir / f"{backup_name}.tar.gz"
        
        state_file = backup_dir / ".backup_state.json"
        
        set_backup_status("running", "데이터 상태 확인 중...", 10)
        
        current_fingerprint = get_current_state_fingerprint(settings)
        
        if state_file.exists():
            try:
                with open(state_file, "r") as f:
                    last_state = json.load(f)
                last_fingerprint = last_state.get("fingerprint")
                last_backup_filename = last_state.get("last_backup_filename")
                
                if current_fingerprint == last_fingerprint and last_backup_filename:
                    last_backup_path = backup_dir / last_backup_filename
                    if last_backup_path.exists():
                        if is_manual:
                            set_backup_status("skipped", "데이터 변경사항이 없어 백업을 건너뛰었습니다.", 100)
                            return "skipped"
                        else:
                            set_backup_status("running", "변경 없음 감지: 하드링크 생성 중...", 50)
                            os.link(last_backup_path, final_archive_path)
                            with open(state_file, "w") as f:
                                json.dump({
                                    "fingerprint": current_fingerprint,
                                    "last_backup_filename": final_archive_path.name
                                }, f)
                            _cleanup_old_backups(backup_dir, keep_count=10)
                            set_backup_status("completed", "백업 생성 완료", 100)
                            return final_archive_path.name
            except Exception:
                pass 

        set_backup_status("running", "데이터베이스 백업 중...", 30)
        
        # 임시 디렉토리에서 압축 진행 (노출 방지)
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir_path = Path(temp_dir)
            temp_db_path = temp_dir_path / "app.db"
            temp_archive_path = temp_dir_path / f"{backup_name}.tar.gz"
            
            try:
                source_conn = sqlite3.connect(settings.db_file_path)
                dest_conn = sqlite3.connect(temp_db_path)
                source_conn.backup(dest_conn)
                dest_conn.close()
                source_conn.close()
            except Exception as e:
                raise Exception(f"Database backup failed: {e}")
            
            set_backup_status("running", "사진 및 미디어 저장소 압축 중...", 60)
            
            try:
                with tarfile.open(temp_archive_path, "w:gz") as tar:
                    # 내부 최상위 폴더명 의존성 제거: 루트에 바로 추가
                    tar.add(temp_db_path, arcname="app.db")
                    if settings.nas_photo_root.exists():
                        tar.add(settings.nas_photo_root, arcname="storage")
            except Exception as e:
                raise Exception(f"Archive creation failed: {e}")

            set_backup_status("running", "최종 파일 기록 중...", 90)
            # 원자적 이동 (Atomic move)
            shutil.move(temp_archive_path, final_archive_path)

        with open(state_file, "w") as f:
            json.dump({
                "fingerprint": current_fingerprint,
                "last_backup_filename": final_archive_path.name
            }, f)

        _cleanup_old_backups(backup_dir, keep_count=10)

        set_backup_status("completed", "백업 생성 완료", 100)
        return final_archive_path.name
        
    except Exception as err:
        set_backup_status("error", f"오류 발생: {str(err)}", 0)
        raise
    finally:
        _backup_lock.release()

def list_backups() -> list[dict]:
    backup_dir = get_backups_dir()
    backups = []
    for file_path in backup_dir.glob("c2gno_backup_*.tar.gz"):
        stat = file_path.stat()
        backups.append({
            "filename": file_path.name,
            "size": stat.st_size,
            "created_at": datetime.datetime.fromtimestamp(stat.st_mtime).isoformat()
        })
    backups.sort(key=lambda x: x["created_at"], reverse=True)
    return backups

def _copy_database(source: Path, destination: Path):
    # SQLite's backup API updates the existing inode, including WAL handling.
    # Other workers' idle pooled connections therefore see the restored DB too.
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src:
        with closing(sqlite3.connect(destination)) as dst:
            src.backup(dst)


def _remove_entry(path: Path):
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink()


@data_lease(exclusive=True)
def restore_backup(filename: str):
    from ..core.database import engine

    if not filename or Path(filename).name != filename or ".." in filename or "\\" in filename:
        raise HTTPException(400, "Invalid filename")
    settings = get_settings()
    archive_path = get_backups_dir() / filename
    if not archive_path.is_file():
        raise HTTPException(404, "Backup archive not found")

    with tempfile.TemporaryDirectory() as directory:
        extracted = Path(directory)
        try:
            with tarfile.open(archive_path, "r:gz") as archive:
                for member in archive.getmembers():
                    if (Path(member.name).is_absolute() or ".." in Path(member.name).parts
                            or not (member.isfile() or member.isdir())):
                        raise ValueError("Archive must contain only regular files and directories")
                archive.extractall(extracted, filter="data")
            base = extracted
            if not (base / "app.db").is_file():
                candidates = list(extracted.glob("*/app.db"))
                if len(candidates) != 1:
                    raise ValueError("Missing or ambiguous app.db")
                base = candidates[0].parent
            source_db = base / "app.db"
            source_storage = base / "storage"
            if not source_storage.is_dir():
                raise ValueError("Missing storage directory")
            with closing(sqlite3.connect(source_db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
                if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                    raise ValueError("Database integrity check failed")
                tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if not {"admins", "exhibitions", "photos", "site_content"} <= tables:
                    raise ValueError("Not an application database")
        except (tarfile.TarError, OSError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(400, f"Invalid backup archive: {exc}") from exc

        root = settings.nas_photo_root
        if settings.db_file_path.is_relative_to(root):
            raise HTTPException(400, "Database must be stored outside the media directory")
        root.mkdir(parents=True, exist_ok=True)
        # Stage inside the mounted filesystem; never rename the mount itself.
        work = Path(tempfile.mkdtemp(prefix=".restore-", dir=root))
        rollback_db = work / "app.db"
        old = work / "old"
        new = work / "new"
        old.mkdir()
        moved = []
        installed = []
        db_touched = False
        preserve_recovery = False
        recovery_marker = settings.db_file_path.parent / '.restore-recovery-required'
        engine.dispose()
        try:
            shutil.copytree(source_storage, new)
            _copy_database(settings.db_file_path, rollback_db)
            recovery_marker.write_text(str(work))
            for entry in list(root.iterdir()):
                if entry == work:
                    continue
                entry.rename(old / entry.name)
                moved.append(entry.name)
            for entry in list(new.iterdir()):
                entry.rename(root / entry.name)
                installed.append(entry.name)
            db_touched = True
            _copy_database(source_db, settings.db_file_path)
        except BaseException as exc:
            try:
                if db_touched:
                    _copy_database(rollback_db, settings.db_file_path)
                for name in installed:
                    _remove_entry(root / name)
                for name in moved:
                    (old / name).rename(root / name)
            except Exception as rollback_error:
                preserve_recovery = True
                raise HTTPException(500, f"Restore and rollback failed; recovery files retained at {work}") from rollback_error
            raise HTTPException(500, "Restore failed; original data retained") from exc
        finally:
            engine.dispose()
            if not preserve_recovery:
                recovery_marker.unlink(missing_ok=True)
                shutil.rmtree(work, ignore_errors=True)
        (get_backups_dir() / ".backup_state.json").unlink(missing_ok=True)


def delete_backup(filename: str):
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
        
    backup_dir = get_backups_dir()
    archive_path = backup_dir / filename
    
    if not archive_path.exists() or not archive_path.is_file():
        raise HTTPException(status_code=404, detail="Backup archive not found")
        
    try:
        archive_path.unlink()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete backup: {e}")
