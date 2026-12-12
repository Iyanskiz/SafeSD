"""county beach water quality. see docs/DATA_SOURCES.md for how the outsystems endpoints work.
the state data.ca.gov dataset is ~9 months behind so it's not used for live status."""
import re
from datetime import datetime

from app.adapters.common import FRESH, make_id, source_ref
from app.models import Hazard, Place, SourceRef
from app.places import beach_sites, km_between
from app.rules import engine
from app.rules.thresholds import BEACH_RADIUS_KM, BEACH_STALE_DAYS
from app.sources import SourceResult, cached, request

SITE = "https://cosdapps.sandiegocounty.gov/sdbeachinfo"
BLOCK = "CoSD_Beach_Water_CW/MainFlow/HomeBlockNew"
CSRF = "T6C+9iB49TLra4jEsMeSckDMNhQ="  # outsystems' standard anonymous token
EVENT_TYPES = {1: "advisory", 2: "closure", 3: "warning"}
REGIONS = [("North", "ScreenDataSetGetRegionsNort"), ("Central", "ScreenDataSetGetRegionsCentral"),
           ("South", "ScreenDataSetGetRegionsSouth")]

_tokens: dict[str, dict[str, str]] = {}  # module version -> endpoint tokens, so we don't redownload 600kb of js


async def _county_fetch() -> dict:
    mv = (await request("GET", f"{SITE}/moduleservices/moduleinfo")).json()["manifest"]["versionToken"]
    if mv not in _tokens:
        js = (await request("GET", f"{SITE}/scripts/CoSD_Beach_Water_CW.MainFlow.HomeBlockNew.mvc.js")).text
        _tokens.clear()
        _tokens[mv] = dict(re.findall(rf'"screenservices/{BLOCK}/(\w+)", "([^"]+)"', js))
    tokens = _tokens[mv]

    async def call(action: str, inputs: dict | None = None):
        body = {"versionInfo": {"moduleVersion": mv, "apiVersion": tokens[action]}, "viewName": "MainFlow.Home"}
        if action.startswith(("DataAction", "ScreenDataSet")):
            body["screenData"] = {"variables": {}}
        if action.startswith("ScreenDataSet"):
            body["inputParameters"] = {"StartIndex": 0, "MaxRecords": 1000}
        elif inputs is not None:
            body["inputParameters"] = inputs
        out = (await request("POST", f"{SITE}/screenservices/{BLOCK}/{action}", json=body,
                             headers={"X-CSRFToken": CSRF})).json()
        if out.get("exception"):
            raise RuntimeError(f"county {action}: {out['exception'].get('message')}")
        if out["versionInfo"].get("hasApiVersionChanged"):
            _tokens.clear()
            raise RuntimeError(f"county {action}: api version changed")
        return out["data"]

    last_update = (await call("DataActionGetLastDateTime"))["LastUpdate"]
    sites = []
    for region, action in REGIONS:
        for row in (await call(action))["List"]["List"]:
            s = row["Site"]
            sites.append({"id": s["Id"], "name": s["LocationName"], "region": region,
                          "lat": float(s["Latitude"]), "lon": float(s["Longitude"])})
    by_coord = {(round(s["lat"], 4), round(s["lon"], 4)): s for s in sites}

    statuses = []
    for type_id, status in EVENT_TYPES.items():
        for p in (await call("ActionGetSitesByTypeNotification", {"EventTypeIdentifier": type_id}))["Out1"]["List"]:
            lat, lon = float(p["Latitude"]), float(p["Longitude"])
            site = by_coord.get((round(lat, 4), round(lon, 4)))
            statuses.append({"status": status, "lat": lat, "lon": lon,
                             "site_id": site["id"] if site else None, "name": site["name"] if site else "Unnamed site"})
    return {"last_update": last_update, "sites": sites, "statuses": statuses}


async def fetch_county() -> SourceResult:
    refresh, max_age = FRESH["beach"]
    return await cached("county_beach", "county_beach", _county_fetch, refresh=refresh, max_age=max_age,
                        fixture="county_beach_status.json")


def beach_to_hazards(data: dict, place: Place, res: SourceResult, now: datetime) -> list[Hazard]:
    as_of = datetime.fromisoformat(data["last_update"].replace("Z", "+00:00"))
    age_days = max(0.0, (now - as_of).total_seconds() / 86400)
    sites = data.get("sites") or beach_sites()
    if not any(km_between(place.lat, place.lon, s["lat"], s["lon"]) <= BEACH_RADIUS_KM for s in sites):
        return []  # no county sampling near here

    groups: dict[str, list[tuple[float, dict]]] = {}
    for s in data["statuses"]:
        km = km_between(place.lat, place.lon, s["lat"], s["lon"])
        if km <= BEACH_RADIUS_KM:
            groups.setdefault(s["status"], []).append((km, s))

    common = dict(type="water_quality", area=place.label, source="SD County DEH", source_url=f"{SITE}/",
                  fetched_at=res.fetched_at, is_stale=res.is_stale, is_official_alert=True)
    details = {"data_as_of": as_of.isoformat(), "data_age_days": round(age_days, 1),
               "data_stale": age_days > BEACH_STALE_DAYS}
    if not groups:
        return [Hazard(id=make_id("county", f"clear:{place.lat},{place.lon}"), kind="beach_clear",
                       severity="info", title="No beach closures or advisories nearby",
                       summary=f"County DEH shows no closures, warnings or advisories within {BEACH_RADIUS_KM:g} km "
                               f"of {place.label}.", details=details, **common)]

    titles = {"closure": "Beach closed", "advisory": "Water quality advisory", "warning": "Water quality warning"}
    out = []
    for status in ("closure", "warning", "advisory"):
        if status not in groups:
            continue
        names = [s["name"] for _, s in sorted(groups[status], key=lambda x: x[0])]
        out.append(Hazard(
            id=make_id("county", f"{status}:{place.lat},{place.lon}"), kind=f"beach_{status}",
            severity=engine.beach_severity(status, age_days),
            title=f"{titles[status]}: {', '.join(names[:2])}{f' +{len(names) - 2} more' if len(names) > 2 else ''}",
            summary=f"County DEH {status} at: {'; '.join(names)}.", value=len(names), unit="sites",
            details={**details, "sites": names}, **common))
    return out


async def beach_hazards(place: Place, now: datetime) -> tuple[list[Hazard], SourceRef]:
    res = await fetch_county()
    return beach_to_hazards(res.data, place, res, now), source_ref("SD County DEH", f"{SITE}/", res)
