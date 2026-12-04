from __future__ import annotations

from dataclasses import dataclass
import json
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from ..core.config import get_settings

IMAGE_TIMEOUT_SECONDS = 15
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
_IMAGE_WORKER = Path(__file__).with_name("image_worker.py")
_image_slots = threading.BoundedSemaphore(2)


@dataclass
class StoredAssets:
    storage_key: str
    original_path: str
    webp_path: str
    thumb_path: str
    width: int
    height: int


def ensure_storage_layout() -> None:
    root = get_settings().nas_photo_root
    for folder in ("originals", "derived/webp", "derived/thumbs"):
        (root / folder).mkdir(parents=True, exist_ok=True)


def stage_upload(source: BinaryIO) -> Path:
    """Copy an upload stream to a private temp file for a queued processing job.

    Queued jobs then hold a path instead of the image bytes, so a multi-file upload no
    longer keeps every file in memory until the last one is processed. The job deletes it.
    """
    with tempfile.NamedTemporaryFile(prefix="c2gno-upload-", delete=False) as staged:
        try:
            shutil.copyfileobj(source, staged)
        except BaseException:
            staged.close()
            Path(staged.name).unlink(missing_ok=True)
            raise
    return Path(staged.name)


def build_storage_key(original_filename: str) -> str:
    suffix = Path(original_filename).suffix.lower() or ".bin"
    return f"{uuid4().hex}{suffix}"


def save_assets(storage_key: str, content: bytes) -> StoredAssets:
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("File size exceeds 20MB")
    if Path(storage_key).name != storage_key or storage_key in ("", ".", ".."):
        raise ValueError("Invalid storage key")
    if not _image_slots.acquire(blocking=False):
        raise RuntimeError("Image processing capacity reached; retry upload")
    try:
        return _save_assets(storage_key, content)
    finally:
        _image_slots.release()


def _save_assets(storage_key: str, content: bytes) -> StoredAssets:
    ensure_storage_layout()
    root = get_settings().nas_photo_root
    original_path = root / "originals" / storage_key
    webp_path = root / "derived/webp" / f"{Path(storage_key).stem}.webp"
    thumb_path = root / "derived/thumbs" / f"{Path(storage_key).stem}_thumb.webp"
    # Keep incomplete files private; publish only after the worker succeeds.
    staging = root / ".processing"
    staging.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=staging) as directory:
        temporary = Path(directory)
        source = temporary / "upload"
        source.write_bytes(content)
        try:
            subprocess.run(
                [sys.executable, str(_IMAGE_WORKER), str(source), str(temporary)],
                check=True, timeout=IMAGE_TIMEOUT_SECONDS,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired as exc:
            # run() kills and waits for the child before raising; no orphan worker.
            raise RuntimeError("Image processing timed out") from exc
        except subprocess.CalledProcessError as exc:
            raise ValueError("Invalid image or image processing failed") from exc
        width, height = json.loads((temporary / "dimensions.json").read_text())
        published = []
        try:
            for src, dst in ((source, original_path),
                             (temporary / "image.webp", webp_path),
                             (temporary / "thumb.webp", thumb_path)):
                src.replace(dst)
                published.append(dst)
        except OSError:
            for path in published:
                path.unlink(missing_ok=True)
            raise
    return StoredAssets(
        storage_key=storage_key,
        original_path=str(original_path.relative_to(root)),
        webp_path=str(webp_path.relative_to(root)),
        thumb_path=str(thumb_path.relative_to(root)),
        width=width, height=height,
    )


def media_url(relative_path: str | None) -> str | None:
    if not relative_path:
        return None
    return f"/media/{relative_path}"


def delete_media_file(relative_path: str | None) -> None:
    if not relative_path:
        return
    root = get_settings().nas_photo_root
    target = root / relative_path
    try:
        target.unlink(missing_ok=True)
    except OSError:
        return
