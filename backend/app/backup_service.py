from __future__ import annotations

import datetime
from contextlib import closing
import hashlib
import json
import os
import shutil
import sqlite3
import tarfile
import tempfile
import threading
import time
from pathlib import Path

from fastapi import HTTPException

from .config import get_settings

# Global Lock to prevent concurrent backup/restore/upload operations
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

def create_backup(is_manual: bool = False) -> str:
    if not _backup_lock.acquire(blocking=False):
        set_backup_status("error", "다른 백업/복원 작업이 이미 진행 중입니다.", 0)
        raise Exception("Backup is already running.")

    try:
        settings = get_settings()
        backup_dir = get_backups_dir()
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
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

def restore_backup(filename: str):
    if not _backup_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Backup or restore is currently in progress. Please wait.")
        
    try:
        settings = get_settings()
        if ".." in filename or "/" in filename or "\\" in filename:
            raise HTTPException(status_code=400, detail="Invalid filename")
            
        backup_dir = get_backups_dir()
        archive_path = backup_dir / filename
        
        if not archive_path.exists() or not archive_path.is_file():
            raise HTTPException(status_code=404, detail="Backup archive not found")
        
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir_path = Path(temp_dir)
            extracted_base = temp_dir_path
            
            # 1. 압축 해제 및 구조 자동 감지
            try:
                with tarfile.open(archive_path, "r:gz") as tar:
                    names = tar.getnames()
                    if not names:
                        raise Exception("Archive is empty")
                        
                    # 구버전(최상위 폴더 존재) 감지
                    is_legacy = False
                    if "app.db" not in names and any(n.endswith("/app.db") for n in names):
                        is_legacy = True
                        archive_basename = filename.replace(".tar.gz", "")
                        extracted_base = temp_dir_path / archive_basename
                        
                    for member in tar.getmembers():
                        if member.name.startswith('/') or '..' in member.name:
                            raise HTTPException(400, "Invalid archive member path")
                    tar.extractall(path=temp_dir_path, filter="data")
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Failed to extract archive: {e}")
                
            extracted_db = extracted_base / "app.db"
            extracted_storage = extracted_base / "storage"
            
            if not extracted_db.exists():
                raise HTTPException(status_code=400, detail="Invalid backup archive: missing app.db")
                
            # 2. 롤백을 위한 현재 데이터 안전 이동 (Atomic Rollback 준비)
            rollback_dir = backup_dir / f"rollback_prep_{int(time.time())}"
            rollback_dir.mkdir(parents=True, exist_ok=True)
            
            try:
                # Move current DB
                if settings.db_file_path.exists():
                    shutil.move(settings.db_file_path, rollback_dir / "app.db")
                
                # Move current storage (rename is atomic and fast)
                if settings.nas_photo_root.exists():
                    settings.nas_photo_root.rename(rollback_dir / "storage")
                    
            except Exception as prep_err:
                # 복원 시작 전에 실패한 경우 제자리로
                if (rollback_dir / "app.db").exists():
                    shutil.move(rollback_dir / "app.db", settings.db_file_path)
                if (rollback_dir / "storage").exists():
                    (rollback_dir / "storage").rename(settings.nas_photo_root)
                shutil.rmtree(rollback_dir, ignore_errors=True)
                raise HTTPException(status_code=500, detail=f"Failed to prepare rollback environment: {prep_err}")

            # 3. 데이터 교체 (본격 복원)
            try:
                # DB 복원
                shutil.move(extracted_db, settings.db_file_path)
                
                # Storage 복원
                settings.nas_photo_root.mkdir(parents=True, exist_ok=True)
                if extracted_storage.exists():
                    for item in extracted_storage.iterdir():
                        if item.is_dir():
                            shutil.copytree(item, settings.nas_photo_root / item.name)
                        else:
                            shutil.copy2(item, settings.nas_photo_root / item.name)
                            
            except Exception as restore_err:
                # 치명적: 복원 중 실패! -> 롤백 실행
                # 새로 쓰던 것들 지우기
                if settings.db_file_path.exists():
                    settings.db_file_path.unlink()
                if settings.nas_photo_root.exists():
                    shutil.rmtree(settings.nas_photo_root)
                
                # 원상 복구
                if (rollback_dir / "app.db").exists():
                    shutil.move(rollback_dir / "app.db", settings.db_file_path)
                if (rollback_dir / "storage").exists():
                    (rollback_dir / "storage").rename(settings.nas_photo_root)
                
                raise HTTPException(status_code=500, detail=f"CRITICAL: Restore failed mid-way, but rollback was successful. Error: {restore_err}")

            # 4. 성공 시 롤백 임시 폴더 삭제
            shutil.rmtree(rollback_dir, ignore_errors=True)
            
            # 다음 번 백업이 반드시 새로 돌도록 상태 파일 삭제
            state_file = backup_dir / ".backup_state.json"
            if state_file.exists():
                try:
                    state_file.unlink()
                except Exception:
                    pass
    finally:
        _backup_lock.release()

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
