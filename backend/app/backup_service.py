from __future__ import annotations

import datetime
import shutil
import sqlite3
import tarfile
import tempfile
from pathlib import Path

from fastapi import HTTPException

from .config import get_settings


def get_backups_dir() -> Path:
    settings = get_settings()
    backup_dir = settings.db_file_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    return backup_dir


def create_backup() -> str:
    settings = get_settings()
    backup_dir = get_backups_dir()
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"c2gno_backup_{timestamp}"
    archive_path = backup_dir / f"{backup_name}.tar.gz"

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_dir_path = Path(temp_dir)
        
        # 1. Backup SQLite Database safely using SQLite online backup API
        temp_db_path = temp_dir_path / "app.db"
        try:
            source_conn = sqlite3.connect(settings.db_file_path)
            dest_conn = sqlite3.connect(temp_db_path)
            source_conn.backup(dest_conn)
            dest_conn.close()
            source_conn.close()
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Database backup failed: {e}")
        
        # 2. Archive DB and Storage Directory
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
        # Using atomic replace to minimize lock issues (move extracted db over the existing one)
        try:
            # We move the file directly over the current DB.
            # In Linux/macOS, this updates the inode and active readers of the old file keep reading until closed.
            shutil.move(extracted_db, settings.db_file_path)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to restore database: {e}")
            
        # 3. Restore Storage Directory
        if extracted_storage.exists():
            try:
                # Remove current contents of the storage directory
                for item in settings.nas_photo_root.iterdir():
                    if item.is_dir():
                        shutil.rmtree(item)
                    else:
                        item.unlink()
                        
                # Copy extracted storage contents back into the storage directory
                for item in extracted_storage.iterdir():
                    if item.is_dir():
                        shutil.copytree(item, settings.nas_photo_root / item.name)
                    else:
                        shutil.copy2(item, settings.nas_photo_root / item.name)
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Failed to restore storage directory: {e}")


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
