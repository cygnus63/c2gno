from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ...core.database import db_context, get_db
from ...core.deps import get_current_admin
from ...models import Admin
from ...services.backup import (
    create_backup,
    delete_backup,
    get_backup_status,
    get_backups_dir,
    list_backups,
    restore_backup,
)
from ...services.scheduler import configure_scheduler, load_scheduler_config


router = APIRouter()


@router.get("/backups")
def get_backups(_: Admin = Depends(get_current_admin)):
    return {"items": list_backups()}


@router.post("/backups", status_code=status.HTTP_202_ACCEPTED)
def trigger_backup(background_tasks: BackgroundTasks, _: Admin = Depends(get_current_admin)):
    background_tasks.add_task(create_backup, True)
    return {"message": "Backup started"}


@router.get("/backups/status")
def backup_status(_: Admin = Depends(get_current_admin)):
    return get_backup_status()


@router.post("/backups/{filename}/restore", status_code=status.HTTP_200_OK)
def trigger_restore(
    filename: str,
    request: Request,
    _: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    # Authentication is complete. Release this request's shared lease before
    # acquiring the exclusive restore lease; any other active session rejects it.
    db.close()
    restore_backup(filename)
    if hasattr(request.app.state, "scheduler"):
        with db_context() as restored_db:
            configure_scheduler(request.app.state.scheduler, load_scheduler_config(restored_db))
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
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    backup_path = get_backups_dir() / filename
    if not backup_path.exists() or not backup_path.is_file():
        raise HTTPException(status_code=404, detail="Backup archive not found")
    return FileResponse(path=backup_path, filename=filename, media_type="application/gzip")
