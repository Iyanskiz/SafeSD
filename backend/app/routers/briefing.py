from typing import Literal, get_args

from fastapi import APIRouter, Query

from app.briefing.builder import build_briefing
from app.briefing.llm import polish_briefing
from app.config import demo_request
from app.models import Activity, Briefing, Profile
from app.places import resolve_place
from app.service import collect
from app.sources import current_now

router = APIRouter()


def parse_activities(raw: str) -> list[str]:
    valid = set(get_args(Activity))
    return [a for a in dict.fromkeys(x.strip().lower() for x in raw.split(",")) if a in valid]


@router.get("/briefing", response_model=Briefing)
async def get_briefing(lat: float | None = None, lon: float | None = None, place_id: str | None = None,
                       label: str | None = Query(None, max_length=40), lang: Literal["en", "es"] = "en",
                       activities: str = Query("", description="comma separated: beach,surf,dog,exercise,kids,sensitive"),
                       demo: bool = False, ai: bool = Query(True, description="false = template text only")):
    demo_request.set(demo)
    place = resolve_place(lat, lon, place_id, label)
    profile = Profile(language=lang, activities=parse_activities(activities))
    now = current_now()
    hazards, sources = await collect(place, now)
    b = build_briefing(place, profile, hazards, sources, now)
    return await polish_briefing(b) if ai else b
