from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageOps

from ..core.config import get_settings

# Watermark logo path — bundled in app/assets/
_LOGO_PATH = Path(__file__).parent.parent / "assets" / "logo_white.png"

# Watermark settings
# Portrait: 15% of width (22*0.7), Landscape: 10% of width (14*0.7)
_WATERMARK_WIDTH_RATIO_PORTRAIT  = 0.154
_WATERMARK_WIDTH_RATIO_LANDSCAPE = 0.098
_WATERMARK_OPACITY = 0.30           # 30% opacity
_WATERMARK_MARGIN_RATIO = 0.07      # margin from bottom = 7% of image short side (higher position)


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


def build_storage_key(original_filename: str) -> str:
    suffix = Path(original_filename).suffix.lower() or ".bin"
    return f"{uuid4().hex}{suffix}"


def _apply_watermark(image: Image.Image) -> Image.Image:
    """Stamp a semi-transparent logo onto the bottom-centre of *image*.

    - Portrait images: logo width = 22% of image width
    - Landscape images: logo width = 14% of image width (less intrusive on wide shots)
    - Opacity: 70%
    - Position: bottom-centre, margin = 7% of short side (higher than before)
    """
    if not _LOGO_PATH.exists():
        return image  # gracefully skip if logo file is missing

    img = image.convert("RGBA")
    w, h = img.size

    # --- choose ratio based on orientation ---
    is_landscape = w >= h
    ratio_to_use = _WATERMARK_WIDTH_RATIO_LANDSCAPE if is_landscape else _WATERMARK_WIDTH_RATIO_PORTRAIT
    logo_target_w = max(60, int(w * ratio_to_use))

    # --- load & resize logo ---
    logo = Image.open(_LOGO_PATH).convert("RGBA")
    scale = logo_target_w / logo.width
    logo_target_h = int(logo.height * scale)
    logo = logo.resize((logo_target_w, logo_target_h), Image.LANCZOS)

    # --- adjust opacity ---
    r, g, b, a = logo.split()
    a = a.point(lambda x: int(x * _WATERMARK_OPACITY))
    logo.putalpha(a)

    # --- position: bottom-centre, higher margin ---
    margin = max(16, int(min(w, h) * _WATERMARK_MARGIN_RATIO))
    x = (w - logo_target_w) // 2
    y = h - logo_target_h - margin

    # composite onto a copy
    canvas = img.copy()
    canvas.paste(logo, (x, y), logo)

    return canvas.convert("RGB")


def save_assets(storage_key: str, original_filename: str, content: bytes) -> StoredAssets:
    ensure_storage_layout()
    root = get_settings().nas_photo_root

    # Save original untouched
    original_path = root / "originals" / storage_key
    original_path.write_bytes(content)

    # Open and orient image
    image = Image.open(BytesIO(content))
    image = ImageOps.exif_transpose(image)
    image = image.convert("RGB")
    width, height = image.size

    webp_name = f"{Path(storage_key).stem}.webp"
    thumb_name = f"{Path(storage_key).stem}_thumb.webp"
    webp_path = root / "derived" / "webp" / webp_name
    thumb_path = root / "derived" / "thumbs" / thumb_name

    # Resize for webp (lightbox) — limit to 2048px for performance/protection
    webp_img = image.copy()
    webp_img.thumbnail((2048, 2048), Image.LANCZOS)

    # Apply watermark to the public webp version (lightbox)
    watermarked = _apply_watermark(webp_img)
    watermarked.save(webp_path, format="WEBP", quality=80, method=6)

    # Thumbnail: NO watermark — clean version for gallery grid
    thumb = image.copy()
    thumb.thumbnail((640, 640))
    thumb.save(thumb_path, format="WEBP", quality=82, method=6)

    return StoredAssets(
        storage_key=storage_key,
        original_path=str(original_path.relative_to(root)),
        webp_path=str(webp_path.relative_to(root)),
        thumb_path=str(thumb_path.relative_to(root)),
        width=width,
        height=height,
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
