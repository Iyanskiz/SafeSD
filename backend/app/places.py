import math
from functools import lru_cache

from fastapi import HTTPException

from app.models import Place
from app.sources import load_fixture

# demo places, stored rounded to 2 decimals like every other location
PRESETS: list[Place] = [
    Place(id="imperial_beach", label="Imperial Beach", lat=32.58, lon=-117.13, tide_station="9410230", coastal=True),
    Place(id="la_jolla_shores", label="La Jolla Shores", lat=32.86, lon=-117.25, tide_station="9410230", coastal=True),
    Place(id="mission_beach", label="Mission Beach", lat=32.77, lon=-117.25, tide_station="9410230", coastal=True),
    Place(id="rancho_bernardo", label="Rancho Bernardo", lat=33.02, lon=-117.08, tide_station="9410230", coastal=False),
    Place(id="ramona", label="Ramona", lat=33.04, lon=-116.87, tide_station="9410230", coastal=False),
]
PRESETS_BY_ID = {p.id: p for p in PRESETS}
# names people type for each preset, so "is mission beach ok?" answers for Mission Beach whatever is picked
PRESET_NAMES = {
    "imperial_beach": ("imperial beach", "imperial"), "la_jolla_shores": ("la jolla shores", "la jolla"),
    "mission_beach": ("mission beach",), "rancho_bernardo": ("rancho bernardo",), "ramona": ("ramona",),
}


def preset_named_in(text: str) -> Place | None:
    """the one preset a question names, or None when it names none or more than one"""
    import re
    import unicodedata
    q = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    hits = [pid for pid, names in PRESET_NAMES.items() if any(re.search(rf"\b{re.escape(n)}\b", q) for n in names)]
    return PRESETS_BY_ID[hits[0]] if len(hits) == 1 else None

TIDE_STATIONS = {"9410230": ("La Jolla", 32.867, -117.257), "9410170": ("San Diego Bay", 32.714, -117.174)}

# roughly san diego county, the app doesn't cover anywhere else
BBOX = (32.5, 33.55, -117.65, -116.05)
COASTAL_KM = 3.0


def round_coord(x: float) -> float:
    return round(x, 2)


def km_between(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))


def nearest_preset(lat: float, lon: float) -> tuple[Place, float]:
    return min(((p, km_between(lat, lon, p.lat, p.lon)) for p in PRESETS), key=lambda x: x[1])


def nearest_station(lat: float, lon: float) -> str:
    return min(TIDE_STATIONS, key=lambda s: km_between(lat, lon, TIDE_STATIONS[s][1], TIDE_STATIONS[s][2]))


def preset_fixture(prefix: str, place: Place) -> str | None:
    """saved fixture to fall back on, only if a demo place is close enough that its data still applies"""
    preset, km = nearest_preset(place.lat, place.lon)
    return f"{prefix}_{preset.id}.json" if km <= 5 else None


@lru_cache
def beach_sites() -> list[dict]:
    return load_fixture("county_beach_sites.json") or []


def is_coastal(lat: float, lon: float) -> bool:
    return any(km_between(lat, lon, s["lat"], s["lon"]) <= COASTAL_KM for s in beach_sites())


def resolve_place(lat: float | None = None, lon: float | None = None, place_id: str | None = None,
                  label: str | None = None) -> Place:
    if place_id:
        if place_id not in PRESETS_BY_ID:
            raise HTTPException(404, f"unknown place_id {place_id}")
        p = PRESETS_BY_ID[place_id]
        return p.model_copy(update={"label": label}) if label else p
    if lat is None or lon is None:
        raise HTTPException(422, "send lat and lon, or a place_id")
    if not (BBOX[0] <= lat <= BBOX[1] and BBOX[2] <= lon <= BBOX[3]):
        raise HTTPException(422, "SafeSD only covers San Diego County for now")

    lat, lon = round_coord(lat), round_coord(lon)
    preset, km = nearest_preset(lat, lon)
    if km <= 2.0:
        return Place(id=preset.id, label=label or preset.label, lat=lat, lon=lon,
                     tide_station=preset.tide_station, coastal=preset.coastal)
    return Place(id=f"{lat},{lon}", label=label or "Your location", lat=lat, lon=lon,
                 tide_station="9410230" if is_coastal(lat, lon) else nearest_station(lat, lon),
                 coastal=is_coastal(lat, lon))
