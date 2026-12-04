"""Cross-process leases shared by DB sessions and backup/restore operations."""
from contextlib import contextmanager
import fcntl

from fastapi import HTTPException

from .config import get_settings


@contextmanager
def data_lease(*, exclusive=False):
    path = get_settings().db_file_path.parent / '.maintenance.lock'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+b') as lock:
        try:
            fcntl.flock(lock, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise HTTPException(409, 'Data is in use or restore is in progress. Please retry.') from exc
        try:
            if (path.parent / '.restore-recovery-required').exists():
                raise HTTPException(503, 'Interrupted restore requires recovery before data can be used.')
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
