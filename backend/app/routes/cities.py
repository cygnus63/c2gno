import json
import threading
from pathlib import Path

from fastapi import APIRouter, Response

router = APIRouter(prefix="/api/public", tags=["cities"])

_CITIES_PATH = Path(__file__).parent.parent / "assets" / "cities_grouped.json"
_EMPTY_LIST = b"[]"
_encoded_cities: dict[str, bytes] | None = None
_load_lock = threading.Lock()


def _encode_json(value) -> bytes:
    # Same arguments as fastapi.responses.JSONResponse.render, so responses stay byte-identical.
    return json.dumps(value, ensure_ascii=False, allow_nan=False, indent=None, separators=(",", ":")).encode("utf-8")


def get_encoded_cities() -> dict[str, bytes]:
    """Country code → pre-encoded JSON city list, built once per worker.

    The parsed asset (~50 MB of Python objects) is discarded after encoding (~9 MB kept),
    and large countries (US: 17k cities) are no longer re-serialized on every request.
    """
    global _encoded_cities
    if _encoded_cities is None:
        with _load_lock:
            if _encoded_cities is None:
                data = {}
                if _CITIES_PATH.exists():
                    with open(_CITIES_PATH, "r") as f:
                        data = json.load(f)
                _encoded_cities = {country: _encode_json(cities) for country, cities in data.items()}
    return _encoded_cities


@router.get("/cities")
def get_cities(country: str):
    body = get_encoded_cities().get(country.upper(), _EMPTY_LIST)
    return Response(content=body, media_type="application/json")
