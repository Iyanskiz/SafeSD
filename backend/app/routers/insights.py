"""/insights: what today means for each activity. /overview: every preset's level plus every county beach status, for the map"""
import asyncio
import logging
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.adapters import beach_water
from app.briefing.builder import build_briefing
from app.briefing.insights import Insights, build_insights
from app.config import demo_request, is_demo
from app.models import Profile
from app.places import PRESETS, resolve_place
from app.service import collect
from app.sources import SourceUnavailable, current_now

log = logging.getLogger("safesd.insights")
router = APIRouter()


@router.get("/insights", response_model=Insights)
async def get_insights(lat: float | None = None, lon: float | None = None, place_id: str | None = None,
                       label: str | None = Query(None, max_length=40), lang: Literal["en", "es"] = "en",
                       demo: bool = False):
    demo_request.set(demo)
    place = resolve_place(lat, lon, place_id, label)
    now = current_now()
    hazards, _ = await collect(place, now)
    return build_insights(place, hazards, now, lang, is_demo())


class PlaceLevel(BaseModel):
    id: str
    label: str
    lat: float
    lon: float
    coastal: bool
    overall: Literal["green", "yellow", "red"] | None  # None if its data couldn't be loaded
    headline: str | None


class BeachStatus(BaseModel):
    name: str
    status: Literal["closure", "warning", "advisory"]
    lat: float
    lon: float


class Overview(BaseModel):
    places: list[PlaceLevel]
    beaches: list[BeachStatus]
    beaches_as_of: datetime | None
    demo_mode: bool = False


@router.get("/overview", response_model=Overview)
async def get_overview(lang: Literal["en", "es"] = "en", demo: bool = False):
    demo_request.set(demo)
    now = current_now()

    async def level(p):
        try:
            hazards, sources = await collect(p, now)
            b = build_briefing(p, Profile(language=lang), hazards, sources, now)
            return PlaceLevel(**p.model_dump(include={"id", "label", "lat", "lon", "coastal"}), overall=b.overall, headline=b.headline)
        except Exception as e:  # one bad place shouldn't blank the map
            log.warning("overview: %s failed: %s", p.id, e)
            return PlaceLevel(**p.model_dump(include={"id", "label", "lat", "lon", "coastal"}), overall=None, headline=None)

    places = await asyncio.gather(*(level(p) for p in PRESETS))
    beaches, as_of = [], None
    try:
        data = (await beach_water.fetch_county()).data
        as_of = datetime.fromisoformat(data["last_update"].replace("Z", "+00:00"))
        seen = set()
        for s in data.get("statuses", []):
            key = (round(s["lat"], 4), round(s["lon"], 4), s["status"])
            if s["status"] in ("closure", "warning", "advisory") and key not in seen:
                seen.add(key)
                beaches.append(BeachStatus(name=s["name"], status=s["status"], lat=s["lat"], lon=s["lon"]))
    except (SourceUnavailable, KeyError, ValueError) as e:
        log.warning("overview: county beach data unavailable: %s", e)
    return Overview(places=places, beaches=beaches, beaches_as_of=as_of, demo_mode=is_demo())
