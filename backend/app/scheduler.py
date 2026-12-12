"""keeps the cache warm for the demo places so briefings load fast"""
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.adapters import airnow, beach_water, noaa_tides, nws
from app.places import PRESETS, TIDE_STATIONS
from app.sources import utcnow

log = logging.getLogger("safesd.scheduler")


async def _run(name, coro):
    try:
        await coro
    except Exception as e:  # cached() already logged details, just don't kill the job
        log.warning("job %s failed: %s", name, type(e).__name__)


async def warm_alerts():
    for p in PRESETS:
        await _run(f"alerts {p.id}", nws.fetch_alerts(p))


async def warm_forecast():
    for p in PRESETS:
        await _run(f"forecast {p.id}", nws.fetch_hourly(p))


async def warm_air():
    for p in PRESETS:
        await _run(f"air {p.id}", airnow.fetch_air(p))


async def warm_tides():
    for station in TIDE_STATIONS:
        await _run(f"tides {station}", noaa_tides.fetch_tides(station, utcnow()))


async def warm_beach():
    await _run("beach", beach_water.fetch_county())


def make_scheduler() -> AsyncIOScheduler:
    sched = AsyncIOScheduler()
    now = utcnow()
    for fn, minutes in [(warm_alerts, 5), (warm_forecast, 60), (warm_air, 60), (warm_tides, 360), (warm_beach, 180)]:
        sched.add_job(fn, "interval", minutes=minutes, next_run_time=now, max_instances=1, coalesce=True)
    return sched
