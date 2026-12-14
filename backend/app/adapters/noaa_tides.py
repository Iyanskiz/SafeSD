from datetime import datetime, timedelta

from app.adapters.common import FRESH, make_id, source_ref
from app.config import TZ
from app.models import Hazard, Place, SourceRef
from app.places import TIDE_STATIONS
from app.rules import engine
from app.sources import SourceResult, cached, request
from app.timefmt import time_text

URL = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"


def station_page(station: str) -> str:
    return f"https://tidesandcurrents.noaa.gov/noaatidepredictions.html?id={station}"


async def fetch_tides(station: str, now: datetime) -> SourceResult:
    day = now.astimezone(TZ).date()

    async def fetch():
        r = await request("GET", URL, params={
            "product": "predictions", "datum": "MLLW", "station": station, "time_zone": "lst_ldt", "units": "english",
            "interval": "hilo", "format": "json", "application": "SafeSD",
            "begin_date": day.strftime("%Y%m%d"), "end_date": (day + timedelta(days=2)).strftime("%Y%m%d")})
        data = r.json()
        if "error" in data:
            raise RuntimeError(str(data["error"])[:200])
        return data

    refresh, max_age = FRESH["tides"]
    return await cached("noaa_tides", f"tides:{station}:{day}", fetch, refresh=refresh, max_age=max_age,
                        fixture=f"noaa_tides_{station}.json")


def tides_to_hazards(data: dict, place: Place, res: SourceResult, now: datetime) -> list[Hazard]:
    station = place.tide_station
    today = now.astimezone(TZ).date()
    preds = []
    for p in data.get("predictions", []):
        t = datetime.strptime(p["t"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
        if t.date() == today:
            preds.append((t, float(p["v"]), p["type"]))
    if not preds:
        return []

    common = dict(type="tide", area=place.label, unit="ft", source="NOAA CO-OPS", source_url=station_page(station),
                  fetched_at=res.fetched_at, is_stale=res.is_stale)
    name = TIDE_STATIONS.get(station, (station,))[0]
    listing = ", ".join(f"{'high' if k == 'H' else 'low'} {v:.1f} ft at {time_text(t)}" for t, v, k in preds)
    out = [Hazard(id=make_id("tide", f"{station}:{today}:summary"), kind="tide_summary", severity="info",
                  title=f"Tides today ({name})", summary=f"Predicted tides at {name} (NOAA {station}): {listing}.",
                  value=max(v for _, v, _ in preds), details={"station": station, "predictions": [
                      {"t": t.isoformat(), "ft": v, "type": k} for t, v, k in preds]}, **common)]

    highs = [x for x in preds if x[2] == "H"]
    lows = [x for x in preds if x[2] == "L"]
    if highs:
        t, v, _ = max(highs, key=lambda x: x[1])
        if engine.is_king_tide(v, station):
            out.append(Hazard(id=make_id("tide", f"{station}:{t}:king"), kind="king_tide", severity="moderate",
                              title=f"King tide: {v:.1f} ft at {time_text(t)}", starts_at=t, value=v,
                              summary=f"Very high predicted tide of {v:.1f} ft (MLLW) at {name}, at or above the "
                                      f"{engine.king_tide_ft(station):.1f} ft king tide level.", **common))
    if lows:
        t, v, _ = min(lows, key=lambda x: x[1])
        if engine.is_tidepool_low(v):
            out.append(Hazard(id=make_id("tide", f"{station}:{t}:low"), kind="low_tide", severity="info",
                              title=f"Very low tide: {v:.1f} ft at {time_text(t)}", starts_at=t, value=v,
                              summary=f"Predicted low tide of {v:.1f} ft (MLLW) at {name}.", **common))
    return out


async def tide_hazards(place: Place, now: datetime) -> tuple[list[Hazard], SourceRef]:
    res = await fetch_tides(place.tide_station, now)
    return tides_to_hazards(res.data, place, res, now), source_ref("NOAA CO-OPS", station_page(place.tide_station), res)
