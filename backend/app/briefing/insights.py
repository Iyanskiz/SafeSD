"""what today means for each activity. all rules, no llm: the verdict, the facts behind it, and the best hour.
go = fine, care = go but watch for something, skip = better not today, na = doesn't apply here (surf inland)"""
import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.briefing.templates import AQI_CATEGORY, missing_text
from app.config import TZ
from app.models import Activity, Hazard, Place
from app.rules import engine
from app.rules import thresholds as TH
from app.timefmt import time_text

Verdict = Literal["go", "care", "skip", "na"]
ORDER = ["go", "care", "skip"]
ACTIVITIES: list[str] = ["beach", "surf", "dog", "exercise", "kids", "sensitive"]

DOG_HOT_F = 85
RUN_HOT_F = 90


class Insight(BaseModel):
    activity: Activity
    verdict: Verdict
    say: str  # one short sentence
    points: list[str]  # the facts it's based on, worst first
    best: str | None = None  # best hour today, if there's one worth naming


class Insights(BaseModel):
    place_label: str
    coastal: bool
    activities: list[Insight]
    generated_at: datetime
    language: Literal["en", "es"]
    demo_mode: bool = False


SAY = {
    "en": {"go": "Good to go.", "care": "Go, with care.", "skip": "Skip it today.", "na": "No ocean here.", "gap": "Check first."},
    "es": {"go": "Adelante.", "care": "Ve, con cuidado.", "skip": "Mejor hoy no.", "na": "Aquí no hay mar.", "gap": "Revisa primero."},
}

# every line the cards can show. {x} bits get filled in below
P = {
    "en": {
        "gap": "No current data on {missing}. Check official sources first.",
        "closed": "Water closed at {sites}: polluted, stay out.",
        "warning": "Bacteria above state limits at {sites}.",
        "advisory": "Water advisory at {sites}: avoid contact.",
        "water_old": "Beach water data is {days} days old, check the County site.",
        "water_ok": "No closures or advisories nearby.",
        "alert": "{event} in effect.",
        "fire": "{name} Fire is about {dist} miles away, {contained}% contained.",
        "quake": "Magnitude {mag} earthquake nearby today, expect aftershocks.",
        "high": "High of {temp}°F around {time}.",
        "aqi": "Air quality is {cat} (AQI {aqi}).",
        "tides": "Tides: {list}.",
        "pools": "Very low tide of {ft} ft at {time}, good for tide pools.",
        "king": "King tide of {ft} ft at {time}, low paths may flood.",
        "pavement": "Asphalt in full sun runs far hotter than the air. If it's too hot for your hand, it's too hot for paws.",
        "dog_water": "Keep your dog out of the water.",
        "inland": "This spot is inland. Pick a beach on the map.",
        "no_hours": "No more daylight hours in today's forecast.",
        "best_cool": "Coolest daylight hour left: {time} ({temp}°F).",
        "best_warm": "Warmest hour left: {time} ({temp}°F).",
        "best_warm_cap": "Warmest hour under {cap}°F: {time} ({temp}°F).",
        "best_wind": "Lightest wind left: {time} ({wind} mph).",
        "best_pools": "Tide pools at {time}.",
        "wind_now": "Wind up to {wind} mph this afternoon.",
    },
    "es": {
        "gap": "Sin datos actuales sobre {missing}. Revisa primero las fuentes oficiales.",
        "closed": "Agua cerrada en {sites}: contaminada, no entres.",
        "warning": "Bacterias sobre el límite estatal en {sites}.",
        "advisory": "Aviso de agua en {sites}: evita el contacto.",
        "water_old": "Los datos del agua tienen {days} días, revisa el sitio del Condado.",
        "water_ok": "No hay cierres ni avisos cerca.",
        "alert": "{event} vigente.",
        "fire": "El incendio {name} está a unas {dist} millas, {contained}% contenido.",
        "quake": "Sismo de magnitud {mag} cerca hoy, espere réplicas.",
        "high": "Máxima de {temp}°F cerca de {time}.",
        "aqi": "La calidad del aire es {cat} (AQI {aqi}).",
        "tides": "Mareas: {list}.",
        "pools": "Marea muy baja de {ft} pies a {time}, buena para pozas.",
        "king": "Marea real de {ft} pies a {time}, caminos bajos pueden inundarse.",
        "pavement": "El asfalto al sol se calienta mucho más que el aire. Si quema tu mano, quema sus patas.",
        "dog_water": "No dejes que tu perro entre al agua.",
        "inland": "Este lugar está tierra adentro. Elige una playa en el mapa.",
        "no_hours": "Ya no quedan horas de luz en el pronóstico de hoy.",
        "best_cool": "Hora de luz más fresca: {time} ({temp}°F).",
        "best_warm": "Hora más cálida: {time} ({temp}°F).",
        "best_warm_cap": "Hora más cálida bajo {cap}°F: {time} ({temp}°F).",
        "best_wind": "Menos viento: {time} ({wind} mph).",
        "best_pools": "Pozas de marea a {time}.",
        "wind_now": "Viento de hasta {wind} mph esta tarde.",
    },
}

ALERT_ES = {"heat": "Alerta de calor", "rip_current": "Aviso de corrientes de resaca", "surf": "Aviso de oleaje alto",
            "beach_hazard": "Aviso de peligros en la playa", "fire_weather": "Alerta de incendio", "wind": "Aviso de viento",
            "flood": "Alerta de inundación", "air_quality": "Alerta de calidad del aire", "other": "Alerta oficial"}


# conditions each activity always shows, after any warnings
CONTEXT = {"beach": ["water", "high", "tides"], "surf": ["water", "tides"], "dog": ["high", "water", "aqi"],
           "exercise": ["aqi", "high"], "kids": ["water", "high", "aqi"], "sensitive": ["aqi", "high"]}


class Today:
    """the pieces of today's hazards each activity cares about"""

    def __init__(self, hazards: list[Hazard], now: datetime):
        by = lambda k: [h for h in hazards if h.kind == k]  # noqa: E731
        self.alerts = sorted(by("nws_alert"), key=lambda h: -engine.rank(h.severity))
        self.forecast = next(iter(by("forecast_temp")), None)
        self.aqi = next(iter(by("aqi")), None)
        self.water = {k.removeprefix("beach_"): h for k in ("beach_closure", "beach_warning", "beach_advisory", "beach_clear")
                      for h in by(k)}
        self.tides = next(iter(by("tide_summary")), None)
        self.low = next(iter(by("low_tide")), None)
        self.gap = next(iter(by("source_gap")), None)
        self.king = next(iter(by("king_tide")), None)
        self.extreme = next((h for h in self.alerts if h.severity == "extreme"), None)
        self.fire = next(iter(sorted(by("wildfire"), key=lambda h: -engine.rank(h.severity))), None)
        self.quake = next(iter(sorted(by("earthquake"), key=lambda h: -engine.rank(h.severity))), None)
        hours = (self.forecast.details.get("hours") if self.forecast else None) or []
        self.hours = [h for h in hours if h.get("day") and datetime.fromisoformat(h["t"]) >= now.replace(minute=0, second=0, microsecond=0)]

    def alerts_of(self, *types: str) -> list[Hazard]:
        return [h for h in self.alerts if h.type in types]

    @property
    def water_stale(self) -> bool:
        return any(h.details.get("data_stale") for h in self.water.values())


def _tidy(s: str) -> str:
    # "2 p. m." followed by the sentence's own period
    return re.sub(r"\.\.(\s|$)", r".\1", s)


class Card:
    def __init__(self, lang: str):
        self.lang, self.verdict, self.points, self.best = lang, "go", [], None

    def bump(self, verdict: str):
        if ORDER.index(verdict) > ORDER.index(self.verdict):
            self.verdict = verdict

    def add(self, key: str, **kw):
        line = _tidy(P[self.lang][key].format(**kw))
        if line not in self.points:
            self.points.append(line)


def _sites(h: Hazard) -> str:
    names = h.details.get("sites") or []
    more = len(names) - 2
    return ", ".join(names[:2]) + (f" +{more}" if more > 0 else "")


def _event(h: Hazard, lang: str) -> str:
    return ALERT_ES.get(h.type, h.title) if lang == "es" else h.title


def _t(iso: str, lang: str) -> str:
    return time_text(datetime.fromisoformat(iso), lang)


def _tide_list(h: Hazard, lang: str) -> str:
    words = {"en": ("high", "low", "ft", "at"), "es": ("alta", "baja", "pies", "a")}[lang]
    return ", ".join(f"{words[0] if p['type'] == 'H' else words[1]} {p['ft']:.1f} {words[2]} {words[3]} {_t(p['t'], lang)}"
                     for p in h.details.get("predictions", []))


def _water(c: Card, d: Today, swim_verdicts: dict[str, str]):
    """beach water status, with how bad each status is for this activity"""
    if d.water_stale:
        h = next(iter(d.water.values()))
        c.add("water_old", days=round(h.details.get("data_age_days", 0)))
        c.bump("care")
        return
    for status in ("closure", "warning", "advisory"):
        if status in d.water:
            key = {"closure": "closed", "warning": "warning", "advisory": "advisory"}[status]
            c.add(key, sites=_sites(d.water[status]))
            c.bump(swim_verdicts[status])
    if not any(s in d.water for s in ("closure", "warning", "advisory")) and "clear" in d.water:
        c.add("water_ok")


def _heat(c: Card, d: Today, care_at: float, skip_at: float | None = None):
    if not d.forecast or d.forecast.value is None:
        return
    temp = d.forecast.value
    if temp >= care_at:
        c.add("high", temp=round(temp), time=time_text(d.forecast.starts_at, c.lang))
        c.bump("skip" if skip_at is not None and temp >= skip_at else "care")


def _air(c: Card, d: Today, care_above: int, skip_above: int):
    if not d.aqi or d.aqi.value is None:
        return
    aqi = d.aqi.value
    if aqi > care_above:
        cat = AQI_CATEGORY[engine.aqi_category(aqi)][c.lang]
        c.add("aqi", cat=cat, aqi=round(aqi))
        c.bump("skip" if aqi > skip_above else "care")


def _alerts(c: Card, d: Today, types: tuple[str, ...], high_verdict: str = "care"):
    for h in d.alerts_of(*types):
        c.add("alert", event=_event(h, c.lang))
        c.bump("skip" if h.severity == "extreme" else high_verdict if engine.rank(h.severity) >= engine.rank("high") else "care")


COOL_HINT_F = 80  # below this every hour is fine, so no "coolest hour" tip


def _coolest(c: Card, d: Today):
    if d.hours and max(x["temp"] for x in d.hours) >= COOL_HINT_F:
        h = min(d.hours, key=lambda x: (x["temp"], x["t"]))
        c.best = P[c.lang]["best_cool"].format(time=_t(h["t"], c.lang), temp=h["temp"])


def build(activity: str, d: Today, place: Place, lang: str) -> Insight:
    c = Card(lang)
    coastal_only = activity in ("beach", "surf")
    if coastal_only and not place.coastal:
        return Insight(activity=activity, verdict="na", say=SAY[lang]["na"], points=[P[lang]["inland"]])

    if activity == "beach":
        _water(c, d, {"closure": "skip", "warning": "skip", "advisory": "care"})
        _alerts(c, d, ("rip_current", "surf", "beach_hazard"))
        _alerts(c, d, ("heat",))
        if d.king:
            c.add("king", ft=f"{d.king.value:.1f}", time=time_text(d.king.starts_at, lang)); c.bump("care")
        _heat(c, d, care_at=TH.TEMP_MODERATE_F)
        if d.hours:
            comfy = [x for x in d.hours if x["temp"] < TH.TEMP_MODERATE_F] or [min(d.hours, key=lambda x: (x["temp"], x["t"]))]
            h = max(comfy, key=lambda x: (x["temp"], x["t"]))
            capped = any(x["temp"] >= TH.TEMP_MODERATE_F for x in d.hours)  # hotter hours left out: say so
            c.best = P[lang]["best_warm_cap" if capped else "best_warm"].format(
                time=_t(h["t"], lang), temp=h["temp"], cap=TH.TEMP_MODERATE_F)

    elif activity == "surf":
        _water(c, d, {"closure": "skip", "warning": "skip", "advisory": "care"})
        _alerts(c, d, ("surf", "rip_current", "beach_hazard"))
        if d.tides:
            c.add("tides", list=_tide_list(d.tides, lang))
        winds = [h for h in d.hours if h.get("wind") is not None]
        if winds:
            top = max(h["wind"] for h in winds)
            if top >= 15:
                c.add("wind_now", wind=top); c.bump("care")
            calm = min(winds, key=lambda x: (x["wind"], x["t"]))
            c.best = P[lang]["best_wind"].format(time=_t(calm["t"], lang), wind=calm["wind"])

    elif activity == "dog":
        _alerts(c, d, ("heat",))
        if d.forecast and d.forecast.value is not None and d.forecast.value >= DOG_HOT_F:
            _heat(c, d, care_at=DOG_HOT_F, skip_at=TH.TEMP_HIGH_F)
            c.add("pavement")
        if place.coastal and any(s in d.water for s in ("closure", "warning", "advisory")):
            c.add("dog_water"); c.bump("care")
        _air(c, d, care_above=150, skip_above=200)
        _coolest(c, d)

    elif activity == "exercise":
        _air(c, d, care_above=100, skip_above=150)
        _alerts(c, d, ("heat", "air_quality", "fire_weather"))
        _heat(c, d, care_at=RUN_HOT_F, skip_at=TH.TEMP_HIGH_F)
        _coolest(c, d)

    elif activity == "kids":
        if place.coastal:
            _water(c, d, {"closure": "care", "warning": "care", "advisory": "care"})
            _alerts(c, d, ("rip_current", "surf", "beach_hazard"))
            if d.low:
                c.add("pools", ft=f"{d.low.value:.1f}", time=time_text(d.low.starts_at, lang))
                c.best = P[lang]["best_pools"].format(time=time_text(d.low.starts_at, lang))
        _alerts(c, d, ("heat",))
        _air(c, d, care_above=100, skip_above=150)
        _heat(c, d, care_at=RUN_HOT_F, skip_at=TH.TEMP_HIGH_F)
        if not c.best:
            _coolest(c, d)

    elif activity == "sensitive":
        _air(c, d, care_above=50, skip_above=100)
        _alerts(c, d, ("heat", "air_quality", "fire_weather", "wind"))
        _heat(c, d, care_at=TH.TEMP_LOW_F, skip_at=TH.TEMP_HIGH_F)
        _coolest(c, d)

    # then the plain conditions behind the verdict, so a "go" still says why
    for k in CONTEXT[activity]:
        if k == "high" and d.forecast and d.forecast.value is not None:
            c.add("high", temp=round(d.forecast.value), time=time_text(d.forecast.starts_at, lang))
        elif k == "aqi" and d.aqi and d.aqi.value is not None:
            c.add("aqi", cat=AQI_CATEGORY[engine.aqi_category(d.aqi.value)][lang], aqi=round(d.aqi.value))
        elif k == "water" and place.coastal and "clear" in d.water and not d.water_stale:
            c.add("water_ok")
        elif k == "tides" and d.tides:
            c.add("tides", list=_tide_list(d.tides, lang))

    # missing data can't add up to a "go"
    if d.gap:
        c.points.insert(0, P[lang]["gap"].format(missing=missing_text(d.gap, lang)))
        c.bump("care")

    # a wildfire or quake nearby matters for every plan outside
    if d.quake and engine.rank(d.quake.severity) >= engine.rank("moderate"):
        c.points.insert(0, P[lang]["quake"].format(mag=d.quake.details.get("mag", "")))
        c.bump("care")
    if d.fire:
        c.points.insert(0, P[lang]["fire"].format(name=d.fire.details.get("name", ""), dist=d.fire.details.get("dist_mi", ""),
                                                  contained=d.fire.details.get("contained", "0")))
        c.bump("care" if d.fire.severity != "high" or activity in ("beach", "surf") else "skip")

    # an evacuation or other extreme alert overrides everything
    if d.extreme:
        c.points.insert(0, P[lang]["alert"].format(event=_event(d.extreme, lang)))
        c.verdict = "skip"
    if not c.best and not d.hours and d.forecast:
        c.best = P[lang]["no_hours"]
    return Insight(activity=activity, verdict=c.verdict, say=SAY[lang]["gap" if d.gap and c.verdict == "care" else c.verdict], points=c.points[:4], best=_tidy(c.best) if c.best else None)


def build_insights(place: Place, hazards: list[Hazard], now: datetime, lang: str, demo: bool) -> Insights:
    d = Today(hazards, now.astimezone(TZ))
    return Insights(place_label=place.label, coastal=place.coastal, generated_at=now, language=lang, demo_mode=demo,
                    activities=[build(a, d, place, lang) for a in ACTIVITIES])
