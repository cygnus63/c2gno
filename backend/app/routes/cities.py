from fastapi import APIRouter
import json
from pathlib import Path

router = APIRouter(prefix="/api/public", tags=["cities"])

_cities_data = None

def get_cities_data():
    global _cities_data
    if _cities_data is None:
        path = Path(__file__).parent.parent / "assets" / "cities_grouped.json"
        if path.exists():
            with open(path, "r") as f:
                _cities_data = json.load(f)
        else:
            _cities_data = {}
    return _cities_data

@router.get("/cities")
def get_cities(country: str):
    data = get_cities_data()
    return data.get(country.upper(), [])
