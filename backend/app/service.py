"""runs every adapter for a place at once. each one can fail without taking the others down."""
import asyncio
import logging
from datetime import datetime

from app.adapters import airnow, beach_water, noaa_tides, nws, threats
from app.adapters.common import make_id
from app.models import Hazard, Place, SourceRef
from app.rules import engine

log = logging.getLogger("safesd.service")

# without a current answer from these we can't call a place clear. tides aren't here, predictions are fixed far ahead
CORE = ("nws_alerts", "nws_forecast", "air", "beach")


def gap_hazard(place: Place, missing: list[str], now: datetime) -> Hazard:
    """missing data is something to warn about, not a quiet day. moderate, so the status can never be green"""
    return Hazard(
        id=make_id("gap", f"{place.lat},{place.lon}:{','.join(missing)}"), type="other", kind="source_gap",
        severity="moderate", title="Some data is missing",
        summary="SafeSD couldn't get current data from every official source, so it can't confirm conditions here.",
        area=place.label, source="SafeSD", source_url=nws.forecast_page(place), fetched_at=now, is_stale=True,
        details={"missing": missing})


async def collect(place: Place, now: datetime) -> tuple[list[Hazard], list[SourceRef]]:
    jobs = {
        "nws_alerts": nws.alert_hazards(place, now),
        "nws_forecast": nws.forecast_hazards(place, now),
        "air": airnow.air_hazards(place, now),
        # nearby wildfires and earthquakes. not core: a quiet day is the normal answer, so a miss doesn't block "clear"
        "wildfire": threats.fire_hazards(place, now),
        "quakes": threats.quake_hazards(place, now),
    }
    if place.coastal:
        jobs["tides"] = noaa_tides.tide_hazards(place, now)
        jobs["beach"] = beach_water.beach_hazards(place, now)

    results = await asyncio.gather(*jobs.values(), return_exceptions=True)
    hazards: list[Hazard] = []
    sources: list[SourceRef] = []
    missing: list[str] = []
    for name, r in zip(jobs, results):
        if isinstance(r, Exception):
            log.warning("%s unavailable for %s: %s", name, place.label, r)
            if name in CORE:
                missing.append(name)
            continue
        found, ref = r
        if ref.is_stale and name in CORE:
            missing.append(name)
            # an old warning is still worth showing, an old "all good" is not
            found = [h for h in found if engine.rank(h.severity) >= engine.rank("moderate")]
        hazards += found
        sources.append(ref)
    if missing:
        hazards.append(gap_hazard(place, missing, now))
    return hazards, sources
