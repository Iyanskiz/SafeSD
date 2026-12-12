import pytest

from app.config import get_settings
from app.models import Hazard
from app.rules import engine
from app.rules import thresholds as T


@pytest.mark.parametrize("temp,sev", [
    (60, "info"), (84, "info"), (84.9, "info"), (85, "low"), (89, "low"), (89.9, "low"),
    (90, "moderate"), (99, "moderate"), (99.9, "moderate"), (100, "high"), (115, "high"),
])
def test_temp(temp, sev):
    assert engine.temp_severity(temp) == sev


@pytest.mark.parametrize("aqi,sev,cat", [
    (0, "info", "good"), (50, "info", "good"), (51, "low", "moderate"), (100, "low", "moderate"),
    (101, "moderate", "usg"), (150, "moderate", "usg"), (151, "high", "unhealthy"), (200, "high", "unhealthy"),
    (201, "extreme", "very_unhealthy"), (300, "extreme", "very_unhealthy"), (301, "extreme", "hazardous"),
])
def test_aqi(aqi, sev, cat):
    assert engine.aqi_severity(aqi) == sev
    assert engine.aqi_category(aqi) == cat


@pytest.mark.parametrize("station,ft,king", [
    ("9410230", 6.99, False), ("9410230", 7.0, True), ("9410230", 7.2, True),
    ("9410170", 7.29, False), ("9410170", 7.3, True),
    ("9999999", 6.99, False), ("9999999", 7.0, True),
])
def test_king_tide(station, ft, king):
    assert engine.is_king_tide(ft, station) is king


def test_king_tide_env_override(monkeypatch):
    monkeypatch.setenv("KING_TIDE_FT", "6.5")
    get_settings.cache_clear()
    assert engine.is_king_tide(6.5, "9410170")
    assert not engine.is_king_tide(6.49, "9410230")


@pytest.mark.parametrize("ft,notable", [(-1.5, True), (-1.0, True), (-0.99, False), (0.5, False)])
def test_tidepool_low(ft, notable):
    assert engine.is_tidepool_low(ft) is notable


@pytest.mark.parametrize("status,age,sev", [
    ("closure", 0, "high"), ("closure", 7, "high"), ("closure", 7.01, "info"),
    ("advisory", 1, "moderate"), ("advisory", 8, "info"), ("warning", 2, "moderate"), ("other", 0, "info"),
])
def test_beach(status, age, sev):
    assert engine.beach_severity(status, age) == sev


@pytest.mark.parametrize("sevs,color", [
    ([], "green"), (["info"], "green"), (["low", "info"], "green"), (["moderate", "low"], "yellow"),
    (["high"], "red"), (["moderate", "extreme"], "red"),
])
def test_overall(sevs, color):
    assert engine.overall(sevs) == color


# every event in the table maps to its own severity when nws gives no severity field
@pytest.mark.parametrize("event,sev", sorted(T.NWS_EVENT_SEVERITY.items()))
def test_nws_event_table(event, sev):
    assert engine.nws_severity(event) == sev


# the handoff's list, spelled out so a typo in the table gets caught
@pytest.mark.parametrize("event,sev", [
    ("Excessive Heat Warning", "extreme"), ("Extreme Heat Warning", "extreme"), ("Flash Flood Warning", "extreme"),
    ("Fire Warning", "extreme"), ("Evacuation Immediate", "extreme"), ("Evacuation - Immediate", "extreme"),
    ("Heat Advisory", "high"), ("Red Flag Warning", "high"), ("High Surf Warning", "high"), ("Flood Warning", "high"),
    ("Rip Current Statement", "high"),
    ("Flood Advisory", "moderate"), ("Flash Flood Watch", "moderate"), ("Fire Weather Watch", "moderate"),
    ("High Surf Advisory", "moderate"), ("Beach Hazards Statement", "moderate"), ("Heat Watch", "moderate"),
    ("Wind Advisory", "moderate"),
])
def test_nws_handoff_list(event, sev):
    assert engine.nws_severity(event) == sev


@pytest.mark.parametrize("event,field,sev", [
    ("Dense Fog Advisory", "Severe", "high"),       # nws field wins when worse
    ("Heat Advisory", "Minor", "high"),             # table wins when worse
    ("Wind Advisory", "Moderate", "moderate"),
    ("Flash Flood Warning", "Minor", "extreme"),
    ("Hazardous Weather Outlook", None, "info"),
    ("Hazardous Weather Outlook", "Unknown", "info"),
    ("Some Brand New Alert", None, "moderate"),     # unknown defaults to moderate
    ("Some Brand New Alert", "Extreme", "extreme"),
])
def test_nws_takes_worse(event, field, sev):
    assert engine.nws_severity(event, field) == sev


@pytest.mark.parametrize("desc,sev", [
    ("Northeast winds 20 to 30 mph with gusts 40 to 55 mph expected.", "moderate"),
    ("winds 25 to 35 mph with gusts up to 57 mph", "moderate"),
    ("winds 30 to 40 mph with gusts to 58 mph", "high"),
    ("Gusts 45 to 65 mph in the mountains.", "high"),
    ("no numbers here", "moderate"),
])
def test_wind_advisory_gusts(desc, sev):
    assert engine.nws_severity("Wind Advisory", "Moderate", desc) == sev


@pytest.mark.parametrize("event,typ", [
    ("Heat Advisory", "heat"), ("Excessive Heat Warning", "heat"), ("Rip Current Statement", "rip_current"),
    ("High Surf Advisory", "surf"), ("Beach Hazards Statement", "beach_hazard"), ("Red Flag Warning", "fire_weather"),
    ("Fire Weather Watch", "fire_weather"), ("Flash Flood Warning", "flood"), ("Coastal Flood Advisory", "flood"),
    ("Wind Advisory", "wind"), ("Blowing Dust Advisory", "wind"), ("Air Quality Alert", "air_quality"),
    ("Evacuation Immediate", "other"), ("Dense Fog Advisory", "other"),
])
def test_nws_type(event, typ):
    assert engine.nws_type(event) == typ


def _h(kind, severity, typ="other", title="x", **kw):
    return Hazard(id="t", type=typ, severity=severity, title=title, summary="", area="Here", source="test",
                  source_url="", fetched_at="2026-12-11T00:00:00Z", kind=kind, **kw)


@pytest.mark.parametrize("hazard,acts,code", [
    # aqi: 51-100 only for sensitive people
    (_h("aqi", "info", "air_quality"), set(), None),
    (_h("aqi", "low", "air_quality"), set(), None),
    (_h("aqi", "low", "air_quality"), {"sensitive"}, "AQI_SENSITIVE_LIMIT_OUTDOOR"),
    (_h("aqi", "moderate", "air_quality"), set(), "AQI_SENSITIVE_LIMIT_OUTDOOR"),
    (_h("aqi", "high", "air_quality"), set(), "AQI_EVERYONE_LIMIT_OUTDOOR"),
    # heat 85-89 only for the heat sensitive groups
    (_h("forecast_temp", "info", "heat"), {"dog"}, None),
    (_h("forecast_temp", "low", "heat"), set(), None),
    (_h("forecast_temp", "low", "heat"), {"surf"}, None),
    (_h("forecast_temp", "low", "heat"), {"exercise"}, "HEAT_SENSITIVE_STAY_COOL"),
    (_h("forecast_temp", "low", "heat"), {"dog"}, "HEAT_PET_PAVEMENT"),
    (_h("forecast_temp", "moderate", "heat"), set(), "HEAT_AVOID_MIDDAY"),
    (_h("forecast_temp", "high", "heat"), {"dog"}, "HEAT_PET_PAVEMENT"),
    # tides
    (_h("king_tide", "moderate", "tide"), set(), "KING_TIDE_LOW_STREETS"),
    (_h("low_tide", "info", "tide"), set(), None),
    (_h("low_tide", "info", "tide"), {"kids"}, "TIDEPOOL_LOW_TIDE"),
    (_h("tide_summary", "info", "tide"), {"surf"}, None),
    # beach
    (_h("beach_closure", "high", "water_quality"), set(), "BEACH_CLOSED_NO_SWIM"),
    (_h("beach_advisory", "moderate", "water_quality"), set(), "BEACH_ADVISORY_AVOID_WATER"),
    (_h("beach_warning", "moderate", "water_quality"), set(), "BEACH_WARNING_AVOID_WATER"),
    (_h("beach_clear", "info", "water_quality"), set(), None),
    (_h("beach_clear", "info", "water_quality"), {"surf"}, "BEACH_OPEN_OK"),
    (_h("beach_closure", "info", "water_quality", details={"data_stale": True}), {"dog"}, "BEACH_LAST_TESTED"),
    (_h("beach_closure", "info", "water_quality", details={"data_stale": True}), set(), None),
    # nws alerts always show
    (_h("nws_alert", "high", "heat", "Heat Advisory"), set(), "HEAT_ALERT_STAY_COOL"),
    (_h("nws_alert", "low", "other", "Dense Fog Advisory"), set(), "OFFICIAL_ALERT"),
    (_h("nws_alert", "extreme", "other", "Evacuation Immediate"), set(), "EVACUATION_FOLLOW_ORDERS"),
    (_h("nws_alert", "extreme", "fire_weather", "Fire Warning"), set(), "EVACUATION_FOLLOW_ORDERS"),
    (_h("nws_alert", "high", "fire_weather", "Red Flag Warning"), set(), "RED_FLAG_NO_SPARKS"),
    (_h("nws_alert", "extreme", "flood", "Flash Flood Warning"), set(), "FLASH_FLOOD_AVOID_CANYONS"),
    (_h("nws_alert", "moderate", "flood", "Coastal Flood Advisory"), set(), "COASTAL_FLOOD_LOW_AREAS"),
    (_h("nws_alert", "high", "flood", "Flood Warning"), set(), "FLOOD_TURN_AROUND"),
    (_h("nws_alert", "high", "rip_current", "Rip Current Statement"), set(), "RIP_CURRENT_SWIM_NEAR_LIFEGUARD"),
    (_h("nws_alert", "moderate", "surf", "High Surf Advisory"), set(), "HIGH_SURF_STAY_OFF_ROCKS"),
    (_h("nws_alert", "moderate", "beach_hazard", "Beach Hazards Statement"), set(), "BEACH_HAZARDS_CAUTION"),
    (_h("nws_alert", "moderate", "wind", "Wind Advisory"), set(), "WIND_SECURE_ITEMS"),
])
def test_advice(hazard, acts, code):
    assert engine.advice_for(hazard, acts) == code
