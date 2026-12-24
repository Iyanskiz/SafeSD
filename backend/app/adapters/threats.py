"""threats that change a place's level: wildfires (NIFC WFIGS) and earthquakes (USGS).
both are free and need no key. a fire or quake far away is ignored, one close by becomes a briefing line."""
import math
from datetime import datetime, timedelta, timezone

from app.adapters.common import make_id, source_ref
from app.models import Hazard, Place, SourceRef
from app.sources import SourceResult, cached, request

WFIGS = ("https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/"
         "WFIGS_Incident_Locations_Current/FeatureServer/0/query")
WFIGS_PAGE = "https://www.nifc.gov/fire-information/maps"
USGS = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson"
USGS_PAGE = "https://earthquake.usgs.gov/earthquakes/map/"

# san diego county plus a margin, so a fire just over the line in riverside or baja still counts
REGION = (-118.2, 32.3, -115.6, 33.8)
FIRE_REFRESH, FIRE_MAX_AGE = timedelta(minutes=10), timedelta(hours=2)
QUAKE_REFRESH, QUAKE_MAX_AGE = timedelta(minutes=5), timedelta(hours=1)

# miles. a fire inside FIRE_HIGH_MI that isn't fully contained is high, inside FIRE_NEAR_MI moderate
FIRE_HIGH_MI, FIRE_NEAR_MI, FIRE_WATCH_MI = 10, 25, 50
QUAKE_RADIUS_MI = 100


def miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


async def fetch_fires() -> SourceResult:
    async def get():
        w, s, e, n = REGION
        r = await request("GET", WFIGS, params={
            "where": "IncidentTypeCategory IN ('WF','RX') OR IncidentTypeCategory IS NULL",
            "geometry": f"{w},{s},{e},{n}", "geometryType": "esriGeometryEnvelope", "inSR": 4326, "outSR": 4326,
            "spatialRel": "esriSpatialRelIntersects", "returnGeometry": "true", "f": "json",
            "outFields": "IncidentName,IncidentSize,PercentContained,FireDiscoveryDateTime,ModifiedOnDateTime_dt,"
                         "IncidentTypeCategory,POOCounty,POOState"})
        data = r.json()
        if "error" in data:
            raise RuntimeError(f"wfigs: {data['error'].get('message', 'error')}")
        return data
    return await cached("wildfire", "wfigs:sd", get, refresh=FIRE_REFRESH, max_age=FIRE_MAX_AGE, fixture="wfigs.json")


def fires(data: dict) -> list[dict]:
    """flat list of fires with lat/lon from the arcgis response"""
    out = []
    for f in data.get("features", []):
        a, g = f.get("attributes") or {}, f.get("geometry") or {}
        if g.get("y") is None or g.get("x") is None:
            continue
        name = (a.get("IncidentName") or "Unnamed").strip().title()
        out.append({"name": name, "lat": g["y"], "lon": g["x"], "acres": a.get("IncidentSize"),
                    "contained": a.get("PercentContained"), "type": a.get("IncidentTypeCategory") or "WF",
                    "discovered": a.get("FireDiscoveryDateTime"), "updated": a.get("ModifiedOnDateTime_dt")})
    return out


def fire_severity(dist_mi: float, contained: float | None, acres: float | None) -> str | None:
    if (contained or 0) >= 100:
        return None
    big = (acres or 0) >= 1000
    if dist_mi <= FIRE_HIGH_MI:
        return "high"
    if dist_mi <= FIRE_NEAR_MI:
        return "high" if big else "moderate"
    if dist_mi <= FIRE_WATCH_MI and big:
        return "low"
    return None


def _ms(v) -> datetime | None:
    try:
        return datetime.fromtimestamp(v / 1000, timezone.utc) if v else None
    except (TypeError, ValueError, OSError):
        return None


async def fire_hazards(place: Place, now: datetime) -> tuple[list[Hazard], SourceRef]:
    res = await fetch_fires()
    out = []
    for f in fires(res.data):
        if f["type"] == "RX":  # planned burns aren't a threat, they show on the watch list instead
            continue
        d = miles(place.lat, place.lon, f["lat"], f["lon"])
        sev = fire_severity(d, f["contained"], f["acres"])
        if sev is None:
            continue
        acres = round(f["acres"] or 0)
        contained = round(f["contained"] or 0)
        out.append(Hazard(
            id=make_id("fire", f"{f['name']}:{f['lat']:.3f},{f['lon']:.3f}"), type="fire", kind="wildfire", severity=sev,
            title=f"{f['name']} Fire", area=place.label, value=round(d, 1), unit="mi",
            summary=f"{f['name']} Fire, about {d:.0f} miles from {place.label}. {acres:,} acres, {contained}% contained.",
            starts_at=_ms(f["discovered"]), source="NIFC", source_url=WFIGS_PAGE, fetched_at=res.fetched_at,
            is_stale=res.is_stale, is_official_alert=True,
            geometry={"type": "Point", "coordinates": [f["lon"], f["lat"]]},
            details={"name": f["name"], "dist_mi": f"{d:.0f}", "acres": f"{acres:,}", "contained": str(contained)}))
    return out, source_ref("NIFC wildfires", WFIGS_PAGE, res)


async def fetch_quakes() -> SourceResult:
    async def get():
        r = await request("GET", USGS)
        return r.json()
    return await cached("earthquakes", "usgs:2.5_day", get, refresh=QUAKE_REFRESH, max_age=QUAKE_MAX_AGE, fixture="usgs_quakes.json")


def quakes_near(data: dict, place: Place) -> list[dict]:
    out = []
    for f in data.get("features", []):
        p, g = f.get("properties") or {}, (f.get("geometry") or {}).get("coordinates") or []
        if len(g) < 2 or p.get("mag") is None:
            continue
        d = miles(place.lat, place.lon, g[1], g[0])
        if d <= QUAKE_RADIUS_MI:
            out.append({"mag": float(p["mag"]), "where": p.get("place") or "", "time": p.get("time"), "url": p.get("url") or USGS_PAGE,
                        "dist_mi": d, "lat": g[1], "lon": g[0], "tsunami": p.get("tsunami") == 1})
    return sorted(out, key=lambda q: -q["mag"])


def quake_severity(mag: float, dist_mi: float, age: timedelta) -> str | None:
    if age > timedelta(hours=24):
        return None
    if mag >= 6 and dist_mi <= QUAKE_RADIUS_MI or mag >= 5 and dist_mi <= 50:
        return "high"
    if mag >= 4.5 and dist_mi <= QUAKE_RADIUS_MI or mag >= 4 and dist_mi <= 30:
        return "moderate"
    if mag >= 3 and dist_mi <= 30:
        return "low"
    return None


async def quake_hazards(place: Place, now: datetime) -> tuple[list[Hazard], SourceRef]:
    res = await fetch_quakes()
    out = []
    for q in quakes_near(res.data, place)[:2]:
        when = _ms(q["time"])
        if when is None:
            continue
        sev = quake_severity(q["mag"], q["dist_mi"], now - when)
        if sev is None:
            continue
        out.append(Hazard(
            id=make_id("quake", f"{q['time']}:{q['lat']:.2f},{q['lon']:.2f}"), type="earthquake", kind="earthquake",
            severity=sev, title=f"M{q['mag']:.1f} earthquake", area=place.label, value=round(q["mag"], 1), unit="M",
            summary=f"Magnitude {q['mag']:.1f} earthquake, {q['where']}, about {q['dist_mi']:.0f} miles from {place.label}.",
            starts_at=when, source="USGS", source_url=q["url"], fetched_at=res.fetched_at, is_stale=res.is_stale,
            is_official_alert=True, geometry={"type": "Point", "coordinates": [q["lon"], q["lat"]]},
            details={"mag": f"{q['mag']:.1f}", "where": q["where"], "dist_mi": f"{q['dist_mi']:.0f}"}))
    return out, source_ref("USGS earthquakes", USGS_PAGE, res)
