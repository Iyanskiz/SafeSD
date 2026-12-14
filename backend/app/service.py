"""runs every adapter for a place at once. each one can fail without taking the others down."""
import asyncio
import logging
from datetime import datetime

from app.adapters import airnow, beach_water, noaa_tides, nws
from app.models import Hazard, Place, SourceRef

log = logging.getLogger("safesd.service")


async def collect(place: Place, now: datetime) -> tuple[list[Hazard], list[SourceRef]]:
    jobs = {
        "nws_alerts": nws.alert_hazards(place, now),
        "nws_forecast": nws.forecast_hazards(place, now),
        "air": airnow.air_hazards(place, now),
    }
    if place.coastal:
        jobs["tides"] = noaa_tides.tide_hazards(place, now)
        jobs["beach"] = beach_water.beach_hazards(place, now)

    results = await asyncio.gather(*jobs.values(), return_exceptions=True)
    hazards: list[Hazard] = []
    sources: list[SourceRef] = []
    for name, r in zip(jobs, results):
        if isinstance(r, Exception):
            log.warning("%s unavailable for %s: %s", name, place.label, r)
            continue
        hazards += r[0]
        sources.append(r[1])
    return hazards, sources
