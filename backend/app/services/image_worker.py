"""Isolated image decoder/encoder. Invoked as a script by storage.py."""
from pathlib import Path
import json
import sys
import warnings
from PIL import Image, ImageOps

MAX_IMAGE_PIXELS = 50_000_000

# Watermark logo path — bundled in app/assets/ (this file runs as a standalone script, so no package imports)
_LOGO_PATH = Path(__file__).parent.parent / "assets" / "logo_white.png"

# Watermark settings
# Portrait: 15.4% of width, Landscape: 9.8% of width
_WATERMARK_WIDTH_RATIO_PORTRAIT  = 0.154
_WATERMARK_WIDTH_RATIO_LANDSCAPE = 0.098
_WATERMARK_OPACITY = 0.30           # 30% opacity
_WATERMARK_MARGIN_RATIO = 0.07      # margin from bottom = 7% of image short side (higher position)


def _apply_watermark(image: Image.Image) -> Image.Image:
    """Stamp a semi-transparent logo onto the bottom-centre of *image*.

    - Portrait images: logo width = 15.4% of image width
    - Landscape images: logo width = 9.8% of image width
    - Opacity: 30%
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
    _, _, _, a = logo.split()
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


def process_image(source: Path, destination: Path) -> None:
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(source, formats=["JPEG", "PNG"]) as original:
            if original.width * original.height > MAX_IMAGE_PIXELS:
                raise ValueError("Image exceeds pixel limit")
            image = ImageOps.exif_transpose(original).convert("RGB")
    width, height = image.size
    webp = image.copy()
    webp.thumbnail((2048, 2048), Image.LANCZOS)
    _apply_watermark(webp).save(destination / "image.webp", format="WEBP", quality=80, method=6)
    image.thumbnail((640, 640))
    image.save(destination / "thumb.webp", format="WEBP", quality=82, method=6)
    (destination / "dimensions.json").write_text(json.dumps([width, height]))


if __name__ == "__main__":
    process_image(Path(sys.argv[1]), Path(sys.argv[2]))
