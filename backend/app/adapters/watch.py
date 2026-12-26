"""the watch list: things worth keeping an eye on that don't always change today's level.
wildfire and quakes again (with the all-clear too), surf, uv, border waits, open shelters, drought and smoke.
every source here is free; smoke from purpleair is the only one that needs a key (PURPLEAIR_API_KEY)."""
import asyncio
import logging
import statistics
from datetime import datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from app.adapters import threats
from app.config import get_settings, is_demo
from app.models import Place
from app.rules import engine
from app.sources import SourceUnavailable, cached, current_now, request
from app.timefmt import time_text

log = logging.getLogger("safesd.watch")
PT = ZoneInfo("America/Los_Angeles")

Level = Literal["green", "yellow", "red", "info"]


class WatchCard(BaseModel):
    id: str
    kind: str
    level: Level
    title: str
    value: str
    detail: str
    source: str
    source_url: str
    fetched_at: datetime | None = None
    is_stale: bool = False


class WatchLink(BaseModel):
    id: str
    title: str
    detail: str
    url: str


class WatchResponse(BaseModel):
    place_label: str
    cards: list[WatchCard]
    links: list[WatchLink]
    missing_keys: list[str] = []
    generated_at: datetime
    language: Literal["en", "es"]


def tr(lang: str, en: str, es: str) -> str:
    return es if lang == "es" else en


# ---- wildfire and quakes (the all-clear shows too, which the briefing never does) ----

async def fire_card(place: Place, lang: str) -> WatchCard:
    res = await threats.fetch_fires()
    found = [f for f in threats.fires(res.data) if (f["contained"] or 0) < 100]
    wild = [f for f in found if f["type"] != "RX"]
    for f in wild:
        f["dist"] = threats.miles(place.lat, place.lon, f["lat"], f["lon"])
    # only fires that could matter here; the feed also lists tiny incidents far over the border
    wild = sorted((f for f in wild if f["dist"] <= threats.FIRE_WATCH_MI), key=lambda f: f["dist"])
    base = dict(id="fire", kind="fire", source="NIFC", source_url=threats.WFIGS_PAGE, fetched_at=res.fetched_at, is_stale=res.is_stale)
    if not wild:
        rx = len(found) - len(wild)
        extra = tr(lang, f" {rx} planned burn{'s' if rx != 1 else ''} listed.", f" {rx} quema{'s' if rx != 1 else ''} planificada{'s' if rx != 1 else ''}.") if rx else ""
        return WatchCard(**base, level="green", title=tr(lang, "Wildfire", "Incendios"), value=tr(lang, "None nearby", "Ninguno cerca"),
                         detail=tr(lang, f"No active wildfires within {threats.FIRE_WATCH_MI} miles right now.", f"No hay incendios activos a menos de {threats.FIRE_WATCH_MI} millas.") + extra)
    f = wild[0]
    sev = threats.fire_severity(f["dist"], f["contained"], f["acres"]) or "info"
    level = "red" if sev == "high" else "yellow" if sev in ("moderate", "low") else "info"
    acres, cont = round(f["acres"] or 0), round(f["contained"] or 0)
    more = len(wild) - 1
    more_t = tr(lang, f" {more} more active in the area.", f" {more} más activos en la zona.") if more else ""
    return WatchCard(**base, level=level, title=tr(lang, "Wildfire", "Incendios"),
                     value=tr(lang, f"{f['name']} Fire, {f['dist']:.0f} mi", f"Incendio {f['name']}, {f['dist']:.0f} mi"),
                     detail=tr(lang, f"{acres:,} acres, {cont}% contained.", f"{acres:,} acres, {cont}% contenido.") + more_t)


async def quake_card(place: Place, lang: str, now: datetime) -> WatchCard:
    res = await threats.fetch_quakes()
    qs = threats.quakes_near(res.data, place)
    base = dict(id="quake", kind="quake", source="USGS", source_url=threats.USGS_PAGE, fetched_at=res.fetched_at, is_stale=res.is_stale)
    if not qs:
        return WatchCard(**base, level="green", title=tr(lang, "Earthquakes", "Sismos"), value=tr(lang, "Quiet", "Tranquilo"),
                         detail=tr(lang, f"No quakes of magnitude 2.5 or more within {threats.QUAKE_RADIUS_MI} miles in the last day.",
                                   f"Ningún sismo de magnitud 2.5 o más a menos de {threats.QUAKE_RADIUS_MI} millas en el último día."))
    q = qs[0]
    when = threats._ms(q["time"])
    age = now - when if when else timedelta(days=1)
    sev = threats.quake_severity(q["mag"], q["dist_mi"], age) or "info"
    level = "red" if sev == "high" else "yellow" if sev == "moderate" else "info"
    hours = max(1, round(age.total_seconds() / 3600))
    return WatchCard(**{**base, "source_url": q["url"]}, level=level, title=tr(lang, "Earthquakes", "Sismos"),
                     value=f"M{q['mag']:.1f}, {q['dist_mi']:.0f} mi",
                     detail=tr(lang, f"{q['where']}, about {hours} h ago. {len(qs)} quake{'s' if len(qs) != 1 else ''} nearby in the last day.",
                               f"{q['where']}, hace unas {hours} h. {len(qs)} sismo{'s' if len(qs) != 1 else ''} cerca en el último día."))


# ---- surf from the nearest wave buoy (NOAA NDBC, the scripps CDIP buoys report there) ----

BUOYS = {"north": ("46225", "Torrey Pines Outer"), "south": ("46232", "Point Loma South")}


async def surf_card(place: Place, lang: str) -> WatchCard | None:
    if not place.coastal:
        return None
    station, name = BUOYS["north"] if place.lat > 32.82 else BUOYS["south"]
    url = f"https://www.ndbc.noaa.gov/data/realtime2/{station}.txt"

    async def get():
        r = await request("GET", url)
        return r.text[:4000]
    res = await cached("ndbc", f"ndbc:{station}", get, refresh=timedelta(minutes=30), max_age=timedelta(hours=3),
                       fixture=f"ndbc_{station}.json")
    wvht = dpd = None
    for line in res.data.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        cols = line.split()
        if len(cols) > 9 and cols[8] != "MM":
            wvht = float(cols[8]) * 3.281
            dpd = None if cols[9] == "MM" else float(cols[9])
            break
    if wvht is None:
        raise SourceUnavailable("ndbc: no wave height")
    level = "red" if wvht >= 8 else "yellow" if wvht >= 5 else "green"
    words = tr(lang, "big" if wvht >= 8 else "moderate" if wvht >= 5 else "small", "grandes" if wvht >= 8 else "moderadas" if wvht >= 5 else "pequeñas")
    per = tr(lang, f" every {dpd:.0f} s", f" cada {dpd:.0f} s") if dpd else ""
    return WatchCard(id="surf", kind="surf", level=level, title=tr(lang, "Surf", "Oleaje"), value=f"{wvht:.0f} ft{per}",
                     detail=tr(lang, f"Waves are {words} at the {name} buoy. Swim near a lifeguard.",
                               f"Olas {words} en la boya {name}. Nade cerca de un salvavidas."),
                     source="NOAA NDBC", source_url=f"https://www.ndbc.noaa.gov/station_page.php?station={station}",
                     fetched_at=res.fetched_at, is_stale=res.is_stale)


# ---- uv index (open-meteo forecast, by location) ----

async def uv_card(place: Place, lang: str) -> WatchCard:
    async def get():
        r = await request("GET", "https://api.open-meteo.com/v1/forecast", params={
            "latitude": place.lat, "longitude": place.lon, "daily": "uv_index_max", "hourly": "uv_index",
            "forecast_days": 1, "timezone": "America/Los_Angeles"})
        return r.json()
    res = await cached("open_meteo_uv", f"uv:{place.lat},{place.lon}", get, refresh=timedelta(hours=2), max_age=timedelta(hours=12),
                       fixture="openmeteo_uv.json")
    uv = ((res.data.get("daily") or {}).get("uv_index_max") or [None])[0]
    if uv is None:
        raise SourceUnavailable("uv: no value")
    hours = (res.data.get("hourly") or {})
    now_hm = current_now().astimezone(PT).strftime("%H:00")
    strong = [t[11:16] for t, v in zip(hours.get("time", []), hours.get("uv_index", []))
              if v is not None and v >= 6 and t[11:16] >= now_hm]  # only hours still ahead today
    level = "red" if uv >= 8 else "yellow" if uv >= 6 else "green"
    band = tr(lang, "very high" if uv >= 8 else "high" if uv >= 6 else "moderate" if uv >= 3 else "low",
              "muy alto" if uv >= 8 else "alto" if uv >= 6 else "moderado" if uv >= 3 else "bajo")
    if strong:
        day = current_now().astimezone(PT).date().isoformat()
        def at(hhmm: str) -> str:
            return time_text(datetime.fromisoformat(f"{day}T{hhmm}").replace(tzinfo=PT), lang)
        detail = tr(lang, f"Strongest from {at(strong[0])} to {at(strong[-1])}. Use sunscreen and shade.",
                    f"Más fuerte entre {at(strong[0])} y {at(strong[-1])}: use protector solar y sombra.")
    else:
        detail = tr(lang, "Sunscreen still helps on long days outside.", "El protector solar ayuda si pasa mucho tiempo afuera.")
    return WatchCard(id="uv", kind="uv", level=level, title=tr(lang, "UV index", "Índice UV"), value=f"{uv:.0f}, {band}",
                     detail=detail, source="Open-Meteo", source_url="https://open-meteo.com/en/docs",
                     fetched_at=res.fetched_at, is_stale=res.is_stale)


# ---- border wait times (CBP) ----

BWT = "https://bwt.cbp.gov/api/bwtnew"


async def border_card(place: Place, lang: str) -> WatchCard | None:
    async def get():
        r = await request("GET", BWT)
        keep = [p for p in r.json() if any(n in (p.get("port_name") or "") for n in ("San Ysidro", "Otay Mesa"))]
        return keep
    res = await cached("cbp_bwt", "bwt:sd", get, refresh=timedelta(minutes=15), max_age=timedelta(hours=2))
    waits = []
    for p in res.data:
        if (p.get("crossing_name") or "").lower() in ("commercial", "cargo"):
            continue
        lane = ((p.get("passenger_vehicle_lanes") or {}).get("standard_lanes") or {})
        mins = lane.get("delay_minutes")
        if mins in (None, "") or not str(mins).isdigit():
            continue
        label = p["port_name"].replace(" Port of Entry", "")
        crossing = (p.get("crossing_name") or "").strip()
        if crossing and crossing.lower() not in ("passenger", "pedestrian", "vehicle"):
            label += f" {crossing}"
        waits.append((label, int(mins)))
    if not waits:
        raise SourceUnavailable("bwt: no current waits")
    waits.sort(key=lambda w: w[1])
    value = ", ".join(f"{n} {m} min" for n, m in waits[:3])
    return WatchCard(id="border", kind="border", level="info", title=tr(lang, "Border waits by car", "Espera en la frontera en auto"),
                     value=value, detail=tr(lang, "Standard car lanes into the US, from CBP.", "Carriles normales para autos hacia EE. UU., según CBP."),
                     source="CBP", source_url="https://bwt.cbp.gov/", fetched_at=res.fetched_at, is_stale=res.is_stale)


# ---- open emergency shelters (FEMA national shelter system) ----

SHELTERS = "https://gis.fema.gov/arcgis/rest/services/NSS/OpenShelters/FeatureServer/0/query"


async def shelter_card(place: Place, lang: str) -> WatchCard:
    async def get():
        w, s, e, n = threats.REGION
        r = await request("GET", SHELTERS, params={
            "where": "1=1", "geometry": f"{w},{s},{e},{n}", "geometryType": "esriGeometryEnvelope", "inSR": 4326,
            "outSR": 4326, "spatialRel": "esriSpatialRelIntersects", "f": "json",
            "outFields": "shelter_name,address,city,state,shelter_status,latitude,longitude,org_name"})
        data = r.json()
        if "error" in data:
            raise RuntimeError("fema shelters: error")
        return data
    res = await cached("fema_shelters", "shelters:sd", get, refresh=timedelta(minutes=30), max_age=timedelta(hours=6))
    open_ = []
    for f in res.data.get("features", []):
        a = f.get("attributes") or {}
        if (a.get("shelter_status") or "").upper() != "OPEN" or a.get("latitude") is None:
            continue
        open_.append((threats.miles(place.lat, place.lon, a["latitude"], a["longitude"]), a))
    open_.sort(key=lambda x: x[0])
    base = dict(id="shelters", kind="shelters", source="FEMA", source_url="https://www.fema.gov/disaster/shelters",
                fetched_at=res.fetched_at, is_stale=res.is_stale)
    if not open_:
        return WatchCard(**base, level="green", title=tr(lang, "Emergency shelters", "Refugios de emergencia"),
                         value=tr(lang, "None open", "Ninguno abierto"),
                         detail=tr(lang, "No emergency shelters are open nearby, which usually means no big emergency.",
                                   "No hay refugios de emergencia abiertos cerca, lo que suele indicar que no hay una gran emergencia."))
    d, a = open_[0]
    return WatchCard(**base, level="yellow", title=tr(lang, "Emergency shelters", "Refugios de emergencia"),
                     value=tr(lang, f"{len(open_)} open", f"{len(open_)} abiertos"),
                     detail=tr(lang, f"Nearest: {a.get('shelter_name', '').title()}, {a.get('address', '').title()}, {a.get('city', '').title()} ({d:.0f} mi).",
                               f"El más cercano: {a.get('shelter_name', '').title()}, {a.get('address', '').title()}, {a.get('city', '').title()} ({d:.0f} mi)."))


# ---- drought (US Drought Monitor, weekly) ----

async def drought_card(place: Place, lang: str, now: datetime) -> WatchCard:
    start = (now - timedelta(days=21)).strftime("%m/%d/%Y")
    end = now.strftime("%m/%d/%Y")

    async def get():
        r = await request("GET", "https://usdmdataservices.unl.edu/api/CountyStatistics/GetDroughtSeverityStatisticsByAreaPercent",
                          params={"aoi": "06073", "startdate": start, "enddate": end, "statisticsType": 1},
                          headers={"Accept": "application/json"})
        return r.json()
    res = await cached("drought", "usdm:06073", get, refresh=timedelta(hours=12), max_age=timedelta(days=10))
    data = res.data if isinstance(res.data, list) else []
    rows = sorted(data, key=lambda r: str(r.get("MapDate") or r.get("mapDate") or ""))
    if not rows:
        raise SourceUnavailable("usdm: no rows")
    latest = {str(k).lower(): v for k, v in rows[-1].items()}
    if latest.get("none") in (None, ""):
        raise SourceUnavailable("usdm: no 'None' share in the response")
    none_pct = float(latest["none"])
    dry = max(0.0, 100 - none_pct)
    base = dict(id="drought", kind="drought", source="US Drought Monitor", source_url="https://droughtmonitor.unl.edu/",
                fetched_at=res.fetched_at, is_stale=res.is_stale)
    if dry < 0.5:
        return WatchCard(**base, level="green", title=tr(lang, "Drought", "Sequía"), value=tr(lang, "None", "Ninguna"),
                         detail=tr(lang, "None of San Diego County is abnormally dry this week.", "Ninguna parte del condado está anormalmente seca esta semana."))
    return WatchCard(**base, level="yellow" if dry < 50 else "red", title=tr(lang, "Drought", "Sequía"),
                     value=tr(lang, f"{dry:.0f}% of county dry", f"{dry:.0f}% del condado seco"),
                     detail=tr(lang, "Check your water district's watering days.", "Revise los días de riego de su distrito de agua."))


# ---- smoke from nearby purpleair sensors (needs PURPLEAIR_API_KEY) ----

def pm25_to_aqi(pm: float) -> int:
    bands = [(0, 9.0, 0, 50), (9.1, 35.4, 51, 100), (35.5, 55.4, 101, 150), (55.5, 125.4, 151, 200),
             (125.5, 225.4, 201, 300), (225.5, 500.4, 301, 500)]
    for lo, hi, alo, ahi in bands:
        if pm <= hi:
            return round((ahi - alo) / (hi - lo) * (max(pm, lo) - lo) + alo)
    return 500


async def smoke_card(place: Place, lang: str) -> WatchCard | None:
    key = get_settings().purpleair_api_key
    if not key or is_demo():
        return None
    d = 0.06  # about 4 miles each way

    async def get():
        r = await request("GET", "https://api.purpleair.com/v1/sensors", headers={"X-API-Key": key}, params={
            "fields": "pm2.5_10minute", "location_type": 0, "max_age": 3600,
            "nwlng": place.lon - d, "nwlat": place.lat + d, "selng": place.lon + d, "selat": place.lat - d})
        return r.json()
    res = await cached("purpleair", f"purpleair:{place.lat},{place.lon}", get, refresh=timedelta(minutes=15), max_age=timedelta(hours=2))
    fields = res.data.get("fields", [])
    if "pm2.5_10minute" not in fields:
        raise SourceUnavailable("purpleair: no pm2.5")
    i = fields.index("pm2.5_10minute")
    vals = [row[i] for row in res.data.get("data", []) if row[i] is not None and 0 <= row[i] < 1000]
    if len(vals) < 2:
        raise SourceUnavailable("purpleair: too few sensors")
    aqi = pm25_to_aqi(statistics.median(vals))
    sev = engine.aqi_severity(aqi)
    level = "red" if engine.rank(sev) >= engine.rank("high") else "yellow" if sev == "moderate" else "green"
    return WatchCard(id="smoke", kind="smoke", level=level, title=tr(lang, "Smoke and dust nearby", "Humo y polvo cerca"),
                     value=f"AQI {aqi}", detail=tr(lang, f"Median of {len(vals)} PurpleAir sensors within about 4 miles.",
                                                  f"Mediana de {len(vals)} sensores PurpleAir a unas 4 millas."),
                     source="PurpleAir", source_url="https://map.purpleair.com/", fetched_at=res.fetched_at, is_stale=res.is_stale)


# ---- tsunami (coastal places only, a standing reminder, warnings come through nws) ----

def tsunami_card(place: Place, lang: str) -> WatchCard | None:
    if not place.coastal:
        return None
    return WatchCard(id="tsunami", kind="tsunami", level="info", title=tr(lang, "Tsunami", "Tsunami"),
                     value=tr(lang, "No warning", "Sin alerta"),
                     detail=tr(lang, "Tsunami warnings show in your briefing. Check the state map to see if your street is in a hazard area.",
                               "Las alertas de tsunami salen en su resumen. Revise el mapa estatal para ver si su calle está en zona de peligro."),
                     source="California Geological Survey", source_url="https://www.conservation.ca.gov/cgs/tsunami/maps")


# ---- official tools with no open data feed: links ----

LINKS = [
    ("alerts", "https://www.alertsandiego.org/", ("Get County emergency alerts", "Reciba alertas de emergencia del Condado"),
     ("AlertSanDiego texts and calls you about evacuations.", "AlertSanDiego le avisa por mensaje y llamada sobre evacuaciones.")),
    ("evac", "https://www.genasysprotect.com/", ("Find your evacuation zone", "Busque su zona de evacuación"),
     ("Genasys Protect shows your zone and any orders for it.", "Genasys Protect muestra su zona y las órdenes vigentes.")),
    ("power", "https://www.sdge.com/outage-center", ("Power outages and shutoffs", "Apagones y cortes preventivos"),
     ("SDG&E's outage map and fire-day power shutoffs.", "El mapa de apagones de SDG&E y los cortes en días de incendio.")),
    ("quakes", "https://myshake.berkeley.edu/", ("Earthquake early warning", "Alerta temprana de sismos"),
     ("MyShake sends ShakeAlert warnings seconds before shaking.", "MyShake envía alertas ShakeAlert segundos antes del temblor.")),
    ("roads", "https://quickmap.dot.ca.gov/", ("Road closures and crashes", "Cierres de vías y choques"),
     ("Caltrans QuickMap shows closures, CHP incidents and traffic.", "Caltrans QuickMap muestra cierres, incidentes de la CHP y tráfico.")),
    ("cool", "https://www.coolzones.org/", ("Cool Zones on hot days", "Zonas frescas en días de calor"),
     ("Free air-conditioned places run by the County.", "Lugares gratis con aire acondicionado del Condado.")),
    ("tsunami", "https://www.conservation.ca.gov/cgs/tsunami/maps", ("Tsunami hazard map", "Mapa de peligro de tsunami"),
     ("See if your street is in a tsunami hazard area.", "Vea si su calle está en una zona de peligro de tsunami.")),
]


def links(lang: str) -> list[WatchLink]:
    return [WatchLink(id=i, url=u, title=tr(lang, *t), detail=tr(lang, *d)) for i, u, t, d in LINKS]


async def build_watch(place: Place, lang: str, now: datetime) -> WatchResponse:
    jobs = [fire_card(place, lang), quake_card(place, lang, now), surf_card(place, lang), uv_card(place, lang),
            smoke_card(place, lang), shelter_card(place, lang), border_card(place, lang), drought_card(place, lang, now)]
    results = await asyncio.gather(*jobs, return_exceptions=True)
    cards = []
    for r in results:
        if isinstance(r, Exception):
            log.info("watch card skipped: %s", r)
            continue
        if r is not None:
            cards.append(r)
    t = tsunami_card(place, lang)
    if t:
        cards.append(t)
    # worst first, quiet ones after
    order = {"red": 0, "yellow": 1, "info": 2, "green": 3}
    cards.sort(key=lambda c: order[c.level])
    missing = [] if get_settings().purpleair_api_key else ["PURPLEAIR_API_KEY"]
    return WatchResponse(place_label=place.label, cards=cards, links=links(lang), missing_keys=missing, generated_at=now, language=lang)
