import re
from datetime import datetime

from app.adapters.common import FRESH, make_id, source_ref, trim
from app.config import TZ
from app.models import Hazard, Place, SourceRef
from app.places import preset_fixture
from app.rules import engine
from app.sources import SourceResult, cached, request
from app.timefmt import time_text

BASE = "https://api.weather.gov"
GEO = {"Accept": "application/geo+json"}


def forecast_page(place: Place) -> str:
    return f"https://forecast.weather.gov/MapClick.php?lat={place.lat}&lon={place.lon}"


async def points(place: Place) -> SourceResult:
    async def fetch():
        # rounding to 2 decimals can drop a beach spot in the ocean, where nws gives a marine zone
        # and no county (so no heat/fire alerts). nudge east until we're on land
        for step in range(4):
            lat, lon = place.lat, round(place.lon + 0.01 * step, 2)
            data = (await request("GET", f"{BASE}/points/{lat},{lon}", headers=GEO)).json()
            if data["properties"].get("county"):
                break
        data["safesd_point"] = [lat, lon]
        return data

    refresh, max_age = FRESH["nws_points"]
    return await cached("nws_points", f"nws_points:{place.lat},{place.lon}", fetch, refresh=refresh,
                        max_age=max_age, fixture=preset_fixture("nws_points", place))


def _point(pts: SourceResult, place: Place) -> tuple[float, float]:
    return tuple(pts.data.get("safesd_point") or (place.lat, place.lon))


async def fetch_alerts(place: Place) -> SourceResult:
    async def fetch():
        lat, lon = _point(await points(place), place)
        return (await request("GET", f"{BASE}/alerts/active", params={"point": f"{lat},{lon}"}, headers=GEO)).json()

    refresh, max_age = FRESH["nws_alerts"]
    return await cached("nws_alerts", f"nws_alerts:{place.lat},{place.lon}", fetch, refresh=refresh,
                        max_age=max_age, fixture=preset_fixture("nws_alerts", place))


async def fetch_hourly(place: Place) -> SourceResult:
    async def fetch():
        pts = await points(place)
        data = (await request("GET", pts.data["properties"]["forecastHourly"], headers=GEO)).json()
        data["properties"]["periods"] = data["properties"]["periods"][:72]
        return data

    refresh, max_age = FRESH["nws_forecast"]
    return await cached("nws_forecast", f"nws_hourly:{place.lat},{place.lon}", fetch, refresh=refresh,
                        max_age=max_age, fixture=preset_fixture("nws_hourly", place))


def _dt(s: str | None) -> datetime | None:
    return datetime.fromisoformat(s) if s else None


def alerts_to_hazards(data: dict, place: Place, res: SourceResult, now: datetime) -> list[Hazard]:
    # nws can send a few versions of the same alert, keep the newest per event
    latest: dict[str, dict] = {}
    for f in data.get("features", []):
        p = f["properties"]
        if p.get("status") != "Actual" or p.get("messageType") == "Cancel":
            continue
        ends = _dt(p.get("ends") or p.get("expires"))
        if ends and ends < now:
            continue
        if p["event"] not in latest or p.get("sent", "") > latest[p["event"]]["properties"].get("sent", ""):
            latest[p["event"]] = f

    out = []
    for f in latest.values():
        p = f["properties"]
        desc = p.get("description") or ""
        text = "\n\n".join(x for x in [p.get("headline"), desc, p.get("instruction")] if x)
        out.append(Hazard(
            id=make_id("nws", p["id"]), type=engine.nws_type(p["event"]), kind="nws_alert",
            severity=engine.nws_severity(p["event"], p.get("severity"), desc),
            title=p["event"], summary=trim(text, 1500), area=place.label, geometry=f.get("geometry"),
            starts_at=_dt(p.get("onset") or p.get("effective")), ends_at=_dt(p.get("ends") or p.get("expires")),
            source="NWS", source_url=forecast_page(place), fetched_at=res.fetched_at, is_stale=res.is_stale,
            is_official_alert=True, details={"area_desc": p.get("areaDesc"), "sender": p.get("senderName")},
        ))
    return out


def hourly_to_hazards(data: dict, place: Place, res: SourceResult, now: datetime) -> list[Hazard]:
    today = now.astimezone(TZ).date()
    periods = [p for p in data["properties"]["periods"] if datetime.fromisoformat(p["startTime"]).date() == today]
    if not periods:
        return []  # old data from another day, don't pretend it's today's forecast
    peak = max(periods, key=lambda p: p["temperature"])
    temp = peak["temperature"] if peak.get("temperatureUnit", "F") == "F" else round(peak["temperature"] * 9 / 5 + 32)
    start = datetime.fromisoformat(peak["startTime"])
    # the whole day hour by hour, so insights can find the coolest or calmest hour
    hours = [{"t": p["startTime"], "temp": _f(p), "wind": wind_mph(p.get("windSpeed")), "day": bool(p.get("isDaytime")),
              "short": p.get("shortForecast", "")} for p in periods]
    return [Hazard(
        id=make_id("nws-forecast", f"{place.lat},{place.lon},{today}"), type="heat", kind="forecast_temp",
        severity=engine.temp_severity(temp), title=f"Forecast high of {temp}°F today",
        summary=f"NWS hourly forecast: high of {temp}°F around {time_text(start)}. {peak.get('shortForecast', '')}".strip(),
        area=place.label, starts_at=start, value=temp, unit="F", source="NWS", source_url=forecast_page(place),
        fetched_at=res.fetched_at, is_stale=res.is_stale, details={"hours": hours},
    )]


def _f(p: dict) -> int:
    return p["temperature"] if p.get("temperatureUnit", "F") == "F" else round(p["temperature"] * 9 / 5 + 32)


def wind_mph(s: str | None) -> int | None:
    """'10 mph' or '5 to 10 mph' -> the top number"""
    nums = [int(x) for x in re.findall(r"\d+", s or "")]
    return max(nums) if nums else None


async def alert_hazards(place: Place, now: datetime) -> tuple[list[Hazard], SourceRef]:
    res = await fetch_alerts(place)
    return alerts_to_hazards(res.data, place, res, now), source_ref("NWS", forecast_page(place), res)


async def forecast_hazards(place: Place, now: datetime) -> tuple[list[Hazard], SourceRef]:
    res = await fetch_hourly(place)
    return hourly_to_hazards(res.data, place, res, now), source_ref("NWS", forecast_page(place), res)
