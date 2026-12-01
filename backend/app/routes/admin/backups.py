from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse

from ...core.deps import get_current_admin
from ...models import Admin
from ...services.backup import create_backup, delete_backup, get_backups_dir, list_backups, restore_backup

router = APIRouter()


@router.get("/backups")
def get_backups(_: Admin = Depends(get_current_admin)):
    return {"items": list_backups()}


@router.post("/backups", status_code=status.HTTP_201_CREATED)
def trigger_backup(_: Admin = Depends(get_current_admin)):
    filename = create_backup()
    return {"filename": filename}


@router.post("/backups/{filename}/restore", status_code=status.HTTP_200_OK)
def trigger_restore(
    filename: str,
    _: Admin = Depends(get_current_admin),
):
    restore_backup(filename)
    return {"message": "Restore successful"}


@router.delete("/backups/{filename}", status_code=status.HTTP_204_NO_CONTENT)
def delete_backup_endpoint(
    filename: str,
    _: Admin = Depends(get_current_admin),
):
    delete_backup(filename)


@router.get("/backups/{filename}/download")
def download_backup(
    filename: str,
    _: Admin = Depends(get_current_admin),
):
    backup_path = get_backups_dir() / filename
    if not backup_path.exists() or not backup_path.is_file():
        raise HTTPException(status_code=404, detail="Backup archive not found")
    return FileResponse(path=backup_path, filename=filename, media_type="application/gzip")
