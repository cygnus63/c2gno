from __future__ import annotations

import datetime
import hashlib
import json
import os
import shutil
import sqlite3
import tarfile
import tempfile
import time
from pathlib import Path

from fastapi import HTTPException

from .config import get_settings


def get_backups_dir() -> Path:
    settings = get_settings()
    backup_dir = settings.db_file_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    return backup_dir


def get_current_state_fingerprint(settings) -> str:
    """시스템의 현재 상태(DB, Storage)에 대한 고유 지문을 생성합니다."""
    # 1. DB mtime and size
    db_path = settings.db_file_path
    if db_path.exists():
        db_stat = db_path.stat()
        db_info = f"{db_stat.st_size}_{db_stat.st_mtime}"
    else:
        db_info = "no_db"

    # 2. Storage info (using file count, sizes, and max mtime to be fast)
    storage_path = settings.nas_photo_root
    if storage_path.exists():
        files = []
        max_mtime = 0.0
        total_size = 0
        for f in storage_path.rglob("*"):
            if f.is_file():
                stat = f.stat()
                files.append(str(f.relative_to(storage_path)))
                total_size += stat.st_size
                if stat.st_mtime > max_mtime:
                    max_mtime = stat.st_mtime
        storage_info = f"{len(files)}_{total_size}_{max_mtime}"
    else:
        storage_info = "no_storage"

    return hashlib.md5(f"{db_info}|{storage_info}".encode('utf-8')).hexdigest()


def _cleanup_old_backups(backup_dir: Path, keep_days: int = 30):
    """지정된 날짜가 지난 백업 파일들을 삭제합니다."""
    now = time.time()
    for file_path in backup_dir.glob("c2gno_backup_*.tar.gz"):
        stat = file_path.stat()
        if stat.st_mtime < now - (keep_days * 86400):
            try:
                file_path.unlink()
            except Exception:
                pass


def create_backup() -> str:
    settings = get_settings()
    backup_dir = get_backups_dir()
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"c2gno_backup_{timestamp}"
    archive_path = backup_dir / f"{backup_name}.tar.gz"
    
    state_file = backup_dir / ".backup_state.json"
    
    # 1. 상태 지문 확인 (데이터 변경 감지)
    current_fingerprint = get_current_state_fingerprint(settings)
    
    if state_file.exists():
        try:
            with open(state_file, "r") as f:
                last_state = json.load(f)
            last_fingerprint = last_state.get("fingerprint")
            last_backup_filename = last_state.get("last_backup_filename")
            
            # 변경이 없고 이전 백업 파일이 온전히 존재한다면 -> 하드링크 생성!
            if current_fingerprint == last_fingerprint and last_backup_filename:
                last_backup_path = backup_dir / last_backup_filename
                if last_backup_path.exists():
                    os.link(last_backup_path, archive_path)
                    
                    # 상태 파일 갱신 (새로운 백업 파일 이름으로)
                    with open(state_file, "w") as f:
                        json.dump({
                            "fingerprint": current_fingerprint,
                            "last_backup_filename": archive_path.name
                        }, f)
                    
                    _cleanup_old_backups(backup_dir, keep_days=30)
                    return archive_path.name
        except Exception:
            pass # 상태 읽기 실패 시 무시하고 새로 백업 진행

    # 2. 변경이 감지되었거나 최초 백업인 경우 (새로 압축)
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_dir_path = Path(temp_dir)
        
        # Backup SQLite Database safely using SQLite online backup API
        temp_db_path = temp_dir_path / "app.db"
        try:
            source_conn = sqlite3.connect(settings.db_file_path)
            dest_conn = sqlite3.connect(temp_db_path)
            source_conn.backup(dest_conn)
            dest_conn.close()
            source_conn.close()
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Database backup failed: {e}")
        
        # Archive DB and Storage Directory
        try:
            with tarfile.open(archive_path, "w:gz") as tar:
                # Add database
                tar.add(temp_db_path, arcname=f"{backup_name}/app.db")
                
                # Add storage
                if settings.nas_photo_root.exists():
                    tar.add(settings.nas_photo_root, arcname=f"{backup_name}/storage")
        except Exception as e:
            if archive_path.exists():
                archive_path.unlink()
            raise HTTPException(status_code=500, detail=f"Archive creation failed: {e}")

    # 3. 새로운 백업 상태 저장
    with open(state_file, "w") as f:
        json.dump({
            "fingerprint": current_fingerprint,
            "last_backup_filename": archive_path.name
        }, f)

    # 4. 30일 경과된 기존 백업 삭제
    _cleanup_old_backups(backup_dir, keep_days=30)

    return archive_path.name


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
    
    # Sort by creation date descending
    backups.sort(key=lambda x: x["created_at"], reverse=True)
    return backups


def restore_backup(filename: str):
    settings = get_settings()
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    backup_dir = get_backups_dir()
    archive_path = backup_dir / filename
    
    if not archive_path.exists() or not archive_path.is_file():
        raise HTTPException(status_code=404, detail="Backup archive not found")
    
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_dir_path = Path(temp_dir)
        
        try:
            with tarfile.open(archive_path, "r:gz") as tar:
                for member in tar.getmembers():
                    if member.name.startswith('/') or '..' in member.name:
                        raise HTTPException(400, "Invalid archive member path")
                tar.extractall(path=temp_dir_path, filter="data")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to extract archive: {e}")
            
        # Archive content is expected to be under a folder named as the archive basename
        archive_basename = filename.replace(".tar.gz", "")
        extracted_base = temp_dir_path / archive_basename
        
        extracted_db = extracted_base / "app.db"
        extracted_storage = extracted_base / "storage"
        
        if not extracted_db.exists():
            raise HTTPException(status_code=400, detail="Invalid backup archive: missing app.db")
            
        # 2. Restore Database
        try:
            shutil.move(extracted_db, settings.db_file_path)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to restore database: {e}")
            
        # 3. Restore Storage Directory
        if extracted_storage.exists():
            try:
                for item in settings.nas_photo_root.iterdir():
                    if item.is_dir():
                        shutil.rmtree(item)
                    else:
                        item.unlink()
                        
                for item in extracted_storage.iterdir():
                    if item.is_dir():
                        shutil.copytree(item, settings.nas_photo_root / item.name)
                    else:
                        shutil.copy2(item, settings.nas_photo_root / item.name)
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Failed to restore storage directory: {e}")

    # 복원 후 상태 지문을 삭제하여, 다음 백업 시 무조건 새로 압축하도록 강제 (안전성 보장)
    state_file = backup_dir / ".backup_state.json"
    if state_file.exists():
        try:
            state_file.unlink()
        except Exception:
            pass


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
