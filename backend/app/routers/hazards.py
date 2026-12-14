from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.config import demo_request
from app.models import Hazard, Place, SourceRef
from app.places import resolve_place
from app.rules.engine import rank
from app.service import collect
from app.sources import current_now

router = APIRouter()


class HazardsResponse(BaseModel):
    place: Place
    hazards: list[Hazard]
    sources: list[SourceRef]


@router.get("/hazards", response_model=HazardsResponse)
async def get_hazards(lat: float | None = None, lon: float | None = None, place_id: str | None = None,
                      label: str | None = Query(None, max_length=40), demo: bool = False):
    """everything we know for a place, unfiltered. for the detail screen and ask sd"""
    demo_request.set(demo)
    place = resolve_place(lat, lon, place_id, label)
    hazards, sources = await collect(place, current_now())
    hazards.sort(key=lambda h: (-rank(h.severity), not h.is_official_alert))
    return HazardsResponse(place=place, hazards=hazards, sources=sources)
