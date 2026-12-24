"""deterministic safety rules. the llm never touches severity, it all gets decided here."""
import logging
import re

from app.config import get_settings
from app.models import Hazard
from app.rules import thresholds as T

log = logging.getLogger("safesd.rules")

ALL = "all"
BEACH_PEOPLE = frozenset({"beach", "surf", "dog", "kids"})
HEAT_PEOPLE = frozenset({"sensitive", "kids", "dog", "exercise"})


def rank(sev: str) -> int:
    return T.SEVERITY_ORDER.index(sev)


def worst(*sevs: str | None) -> str:
    return max((s for s in sevs if s), key=rank, default="info")


# ---- severity ----

GUST_RE = re.compile(r"gusts?\b[^.]{0,60}?(\d{2,3})\s*mph", re.I)


def max_gust_mph(text: str) -> int:
    return max((int(x) for x in GUST_RE.findall(text or "")), default=0)


def nws_severity(event: str, nws_field: str | None = None, description: str = "") -> str:
    if "evacuation" in event.lower():
        base = "extreme"
    elif event in T.NWS_EVENT_SEVERITY:
        base = T.NWS_EVENT_SEVERITY[event]
    else:
        log.warning("unknown nws event %r, using moderate", event)
        base = "moderate"
    if event == "Wind Advisory" and max_gust_mph(description) >= T.WIND_GUST_HIGH_MPH:
        base = worst(base, "high")
    return worst(base, T.NWS_SEVERITY_FIELD.get(nws_field or ""))


def nws_type(event: str) -> str:
    e = event.lower()
    if "evacuation" in e or "shelter" in e:
        return "other"
    if "tsunami" in e:
        return "tsunami"
    if "earthquake" in e:
        return "earthquake"
    for words, t in [(("heat",), "heat"), (("rip current",), "rip_current"), (("surf",), "surf"),
                     (("beach hazard",), "beach_hazard"), (("red flag", "fire"), "fire_weather"),
                     (("flood",), "flood"), (("wind", "dust"), "wind"), (("air quality", "air stagnation"), "air_quality")]:
        if any(w in e for w in words):
            return t
    return "other"


def temp_severity(temp_f: float) -> str:
    if temp_f >= T.TEMP_HIGH_F:
        return "high"
    if temp_f >= T.TEMP_MODERATE_F:
        return "moderate"
    if temp_f >= T.TEMP_LOW_F:
        return "low"
    return "info"


def aqi_severity(aqi: float) -> str:
    for top, sev in T.AQI_LEVELS:
        if aqi <= top:
            return sev
    return "extreme"


def aqi_category(aqi: float) -> str:
    for top, cat in [(50, "good"), (100, "moderate"), (150, "usg"), (200, "unhealthy"), (300, "very_unhealthy")]:
        if aqi <= top:
            return cat
    return "hazardous"


def king_tide_ft(station: str) -> float:
    override = get_settings().king_tide_ft
    if override is not None:
        return override
    return T.KING_TIDE_FT_BY_STATION.get(station, T.KING_TIDE_FT_DEFAULT)


def is_king_tide(height_ft: float, station: str) -> bool:
    return height_ft >= king_tide_ft(station)


def is_tidepool_low(height_ft: float) -> bool:
    return height_ft <= T.TIDEPOOL_LOW_FT


def beach_severity(status: str, data_age_days: float) -> str:
    if data_age_days > T.BEACH_STALE_DAYS:
        return "info"
    return {"closure": "high", "advisory": "moderate", "warning": "moderate"}.get(status, "info")


def overall(severities: list[str]) -> str:
    top = worst(*severities)
    if rank(top) >= rank("high"):
        return "red"
    if top == "moderate":
        return "yellow"
    return "green"


# ---- advice ----

def _pick(h: Hazard, activities: set[str]) -> tuple[str | None, object]:
    k = h.kind
    if k == "source_gap":
        return "DATA_GAP", ALL
    if k == "nws_alert":
        e = h.title.lower()
        if "evacuation" in e or "shelter in place" in e or e == "fire warning":
            return "EVACUATION_FOLLOW_ORDERS", ALL
        if "coastal flood" in e:
            return "COASTAL_FLOOD_LOW_AREAS", ALL
        if "flash flood" in e:
            return "FLASH_FLOOD_AVOID_CANYONS", ALL
        if "tsunami" in e:
            return ("TSUNAMI_MOVE_INLAND" if "warning" in e else "TSUNAMI_STAY_OFF_BEACH"), ALL
        return {
            "heat": "HEAT_ALERT_STAY_COOL", "rip_current": "RIP_CURRENT_SWIM_NEAR_LIFEGUARD",
            "surf": "HIGH_SURF_STAY_OFF_ROCKS", "beach_hazard": "BEACH_HAZARDS_CAUTION",
            "fire_weather": "RED_FLAG_NO_SPARKS", "flood": "FLOOD_TURN_AROUND", "wind": "WIND_SECURE_ITEMS",
        }.get(h.type, "OFFICIAL_ALERT"), ALL

    if k == "forecast_temp":
        if h.severity == "info":
            return None, ALL
        if "dog" in activities:
            code = "HEAT_PET_PAVEMENT"
        elif h.severity == "low":
            code = "HEAT_SENSITIVE_STAY_COOL"
        else:
            code = "HEAT_AVOID_MIDDAY"
        return code, (HEAT_PEOPLE if h.severity == "low" else ALL)

    if k == "aqi":
        if h.severity == "info":
            return None, ALL
        if h.severity == "low":
            return "AQI_SENSITIVE_LIMIT_OUTDOOR", frozenset({"sensitive"})
        if h.severity == "moderate":
            return "AQI_SENSITIVE_LIMIT_OUTDOOR", ALL
        return "AQI_EVERYONE_LIMIT_OUTDOOR", ALL

    if k == "wildfire":
        return "WILDFIRE_NEARBY", ALL
    if k == "earthquake":
        return "QUAKE_RECENT", ALL

    if k == "king_tide":
        return "KING_TIDE_LOW_STREETS", ALL
    if k == "low_tide":
        return "TIDEPOOL_LOW_TIDE", frozenset({"beach", "kids", "surf"})

    if k in ("beach_closure", "beach_advisory", "beach_warning", "beach_clear"):
        if h.details.get("data_stale"):
            return "BEACH_LAST_TESTED", BEACH_PEOPLE
        return {"beach_closure": ("BEACH_CLOSED_NO_SWIM", ALL), "beach_advisory": ("BEACH_ADVISORY_AVOID_WATER", ALL),
                "beach_warning": ("BEACH_WARNING_AVOID_WATER", ALL), "beach_clear": ("BEACH_OPEN_OK", BEACH_PEOPLE)}[k]

    return None, ALL


def advice_for(h: Hazard, activities: set[str]) -> str | None:
    """advice code for this hazard and profile, or None if it shouldn't show.
    high and extreme always show no matter the profile."""
    code, audience = _pick(h, activities)
    if code is None:
        return None
    if rank(h.severity) >= rank("high") or audience == ALL or audience & activities:
        return code
    return None
