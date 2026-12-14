"""air quality. airnow (station readings) when we have a key, open-meteo (model estimate, no key) otherwise."""
from datetime import datetime

from app.adapters.common import FRESH, make_id, source_ref
from app.config import get_settings, is_demo
from app.models import Hazard, Place, SourceRef
from app.places import preset_fixture
from app.rules import engine
from app.sources import SourceResult, SourceUnavailable, cached, request

AIRNOW = "https://www.airnowapi.org/aq/observation/latLong/current/"
OPEN_METEO = "https://air-quality-api.open-meteo.com/v1/air-quality"
URLS = {"AirNow": "https://www.airnow.gov/?city=San%20Diego&state=CA&country=USA",
        "Open-Meteo": "https://open-meteo.com/en/docs/air-quality-api"}
CATEGORY_EN = {"good": "Good", "moderate": "Moderate", "usg": "Unhealthy for Sensitive Groups",
               "unhealthy": "Unhealthy", "very_unhealthy": "Very Unhealthy", "hazardous": "Hazardous"}


async def fetch_air(place: Place) -> tuple[SourceResult, str]:
    s = get_settings()
    refresh, max_age = FRESH["air"]
    key = f"{place.lat},{place.lon}"

    airnow_res = None
    if s.airnow_api_key and not is_demo():
        async def airnow():
            r = await request("GET", AIRNOW, params={"format": "application/json", "latitude": place.lat,
                                                      "longitude": place.lon, "distance": 25, "API_KEY": s.airnow_api_key})
            data = r.json()
            if not [o for o in data if o.get("AQI", -1) >= 0]:
                raise SourceUnavailable("airnow: no monitors nearby")
            return data
        try:
            airnow_res = await cached("airnow", f"airnow:{key}", airnow, refresh=refresh, max_age=max_age)
            if not airnow_res.is_stale:
                return airnow_res, "AirNow"
        except SourceUnavailable:
            pass

    async def open_meteo():
        r = await request("GET", OPEN_METEO, params={"latitude": place.lat, "longitude": place.lon,
                                                      "current": "us_aqi,us_aqi_pm2_5,us_aqi_ozone,pm2_5,ozone",
                                                      "timezone": "America/Los_Angeles"})
        return r.json()

    try:
        res = await cached("open_meteo_aq", f"openmeteo_aq:{key}", open_meteo, refresh=refresh, max_age=max_age,
                           fixture=preset_fixture("openmeteo_aq", place))
    except SourceUnavailable:
        if airnow_res:
            return airnow_res, "AirNow"
        raise
    # both stale, use whichever is newer
    if res.is_stale and airnow_res and airnow_res.fetched_at > res.fetched_at:
        return airnow_res, "AirNow"
    return res, "Open-Meteo"


def air_to_hazards(data, provider: str, place: Place, res: SourceResult) -> list[Hazard]:
    if provider == "AirNow":
        obs = [o for o in data if o.get("AQI", -1) >= 0]
        if not obs:
            return []
        top = max(obs, key=lambda o: o["AQI"])
        aqi, pollutant = top["AQI"], top["ParameterName"]
        how = f"AirNow reading from {top.get('ReportingArea', 'a nearby monitor')}"
    else:
        cur = data.get("current") or {}
        aqi = cur.get("us_aqi")
        if aqi is None:
            return []
        pollutant = "PM2.5" if (cur.get("us_aqi_pm2_5") or 0) >= (cur.get("us_aqi_ozone") or 0) else "ozone"
        how = "Open-Meteo model estimate (not a station reading)"

    cat = CATEGORY_EN[engine.aqi_category(aqi)]
    return [Hazard(
        id=make_id("aqi", f"{provider}:{place.lat},{place.lon}"), type="air_quality", kind="aqi",
        severity=engine.aqi_severity(aqi), title=f"Air quality: {cat} (AQI {aqi})",
        summary=f"{how}. US AQI {aqi}, mostly from {pollutant}.", area=place.label, value=aqi, unit="AQI",
        source=provider, source_url=URLS[provider], fetched_at=res.fetched_at, is_stale=res.is_stale,
        details={"pollutant": pollutant, "provider": provider},
    )]


async def air_hazards(place: Place, now: datetime) -> tuple[list[Hazard], SourceRef]:
    res, provider = await fetch_air(place)
    return air_to_hazards(res.data, provider, place, res), source_ref(provider, URLS[provider], res)
