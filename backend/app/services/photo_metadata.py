from __future__ import annotations

import re
from datetime import datetime
from io import BytesIO

from PIL import Image


# Patterns tried in order; first match wins
_FILENAME_DATE_PATTERNS = [
    # YYYYMMDD_HHMMSS  e.g. IMG_20240315_143022.jpg
    (re.compile(r"(\d{4})(\d{2})(\d{2})[_\-T](\d{2})(\d{2})(\d{2})"), "datetime"),
    # YYYY-MM-DD  e.g. 2024-03-15.jpg
    (re.compile(r"(\d{4})-(\d{2})-(\d{2})"), "date"),
    # YYYYMMDD  e.g. DSC_20240315.jpg
    (re.compile(r"(\d{4})(\d{2})(\d{2})"), "date"),
]


def parse_filename_datetime(filename: str) -> datetime | None:
    """Try to extract a datetime from a camera/phone filename.
    Returns None if no recognisable pattern is found."""
    stem = filename.rsplit(".", 1)[0]  # strip extension
    for pattern, kind in _FILENAME_DATE_PATTERNS:
        m = pattern.search(stem)
        if not m:
            continue
        try:
            if kind == "datetime":
                y, mo, d, h, mi, s = (int(x) for x in m.groups())
                # Basic sanity check
                if 2000 <= y <= 2099 and 1 <= mo <= 12 and 1 <= d <= 31:
                    return datetime(y, mo, d, h, mi, s)
            else:
                y, mo, d = (int(x) for x in m.groups())
                if 2000 <= y <= 2099 and 1 <= mo <= 12 and 1 <= d <= 31:
                    return datetime(y, mo, d)
        except (ValueError, OverflowError):
            continue
    return None


def extract_numeric_suffix(filename: str) -> int | None:
    """Return the last run of digits in the filename stem (e.g. DSC_1042 → 1042).
    Used as a last-resort ordering key when no date is available."""
    stem = filename.rsplit(".", 1)[0]
    nums = re.findall(r"\d+", stem)
    return int(nums[-1]) if nums else None


def _ratio_to_float(value):
    if value is None:
        return None
    if hasattr(value, "numerator") and hasattr(value, "denominator") and value.denominator:
        return float(value.numerator) / float(value.denominator)
    if isinstance(value, tuple) and len(value) == 2 and value[1]:
        return float(value[0]) / float(value[1])
    return float(value)


def extract_exif(content: bytes) -> dict:
    image = Image.open(BytesIO(content), formats=["JPEG", "PNG"])
    exif = image.getexif()
    captured = exif.get(36867) or exif.get(36868)
    lens = exif.get(42036) or exif.get(42037)
    aperture = _ratio_to_float(exif.get(33437))
    exposure = exif.get(33434)
    iso = exif.get(34855)

    captured_at = None
    if captured:
        try:
            captured_at = datetime.strptime(captured, "%Y:%m:%d %H:%M:%S")
        except ValueError:
            captured_at = None

    shutter_speed = None
    if exposure:
        exposure_value = _ratio_to_float(exposure)
        if exposure_value and exposure_value > 0:
            if exposure_value >= 1:
                shutter_speed = f"{exposure_value:.1f}s"
            else:
                shutter_speed = f"1/{round(1 / exposure_value)}"

    return {
        "captured_at": captured_at,
        "lens": str(lens) if lens else None,
        "aperture": round(aperture, 2) if aperture else None,
        "shutter_speed": shutter_speed,
        "iso": int(iso) if iso else None,
    }

