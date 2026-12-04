from __future__ import annotations

import httpx
import logging

from ..core.config import get_settings


logger = logging.getLogger(__name__)


def _nominatim_user_agent() -> str:
    contact = get_settings().nominatim_contact
    return f"c2gno-agent/1.0 ({contact})" if contact else "c2gno-agent/1.0"


async def get_korean_city_name(city_en: str) -> str | None:
    if not city_en:
        return None
    try:
        headers = {"User-Agent": _nominatim_user_agent()}
        url = f"https://nominatim.openstreetmap.org/search?city={city_en}&format=json&accept-language=ko"
        async with httpx.AsyncClient() as client:
            r = await client.get(url, headers=headers, timeout=5.0)
            r.raise_for_status()
            data = r.json()
            if data and isinstance(data, list) and len(data) > 0:
                return data[0].get("name")
    except Exception as e:
        logger.warning(f"Failed to fetch Korean city name for {city_en}: {e}")
    return None
