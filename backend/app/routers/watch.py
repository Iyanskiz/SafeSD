from typing import Literal

from fastapi import APIRouter, Query

from app.adapters.watch import WatchResponse, build_watch
from app.config import demo_request
from app.places import resolve_place
from app.sources import current_now

router = APIRouter()


@router.get("/watch", response_model=WatchResponse)
async def get_watch(lat: float | None = None, lon: float | None = None, place_id: str | None = None,
                    label: str | None = Query(None, max_length=40), lang: Literal["en", "es"] = "en", demo: bool = False):
    """the watch list: wildfire, quakes, surf, uv, smoke, shelters, border waits, drought and tsunami,
    plus links to official tools that have no open data (evacuation zones, outages, alerts)"""
    demo_request.set(demo)
    place = resolve_place(lat, lon, place_id, label)
    return await build_watch(place, lang, current_now())
