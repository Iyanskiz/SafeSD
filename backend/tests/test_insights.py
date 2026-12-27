from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.adapters.nws import wind_mph
from app.briefing.insights import ACTIVITIES, build_insights
from app.config import TZ
from app.main import app
from app.models import Hazard
from app.places import PRESETS_BY_ID

NOW = datetime(2026, 7, 14, 9, 0, tzinfo=TZ)
IB, RAMONA = PRESETS_BY_ID["imperial_beach"], PRESETS_BY_ID["ramona"]


def hz(kind, type_, severity="info", value=None, title="x", starts_at=None, details=None, official=False):
    return Hazard(id=f"{kind}-{value}", kind=kind, type=type_, severity=severity, title=title, summary="", area="IB",
                  value=value, starts_at=starts_at, details=details or {}, source="test", source_url="https://x",
                  fetched_at=NOW, is_official_alert=official)


def hours(temps, winds=None):
    return [{"t": (NOW + timedelta(hours=i)).isoformat(), "temp": t, "wind": (winds or [5] * len(temps))[i],
             "day": True, "short": "Sunny"} for i, t in enumerate(temps)]


def forecast(high, temps=None, winds=None):
    return hz("forecast_temp", "heat", value=high, starts_at=NOW + timedelta(hours=5),
              details={"hours": hours(temps or [high - 10, high - 5, high, high - 3], winds)})


def aqi(v):
    return hz("aqi", "air_quality", value=v)


def closure():
    return hz("beach_closure", "water_quality", "high", value=2, official=True,
              details={"sites": ["IB Pier", "Carnation Ave"], "data_age_days": 0.5, "data_stale": False})


def run(hazards, place=IB, lang="en"):
    return {i.activity: i for i in build_insights(place, hazards, NOW, lang, False).activities}


def test_every_activity_always_answered():
    out = run([forecast(70), aqi(30)])
    assert list(out) == ACTIVITIES
    assert all(i.verdict == "go" for i in out.values())


def test_closed_water():
    out = run([closure(), forecast(72), aqi(30)])
    assert out["surf"].verdict == "skip" and out["beach"].verdict == "skip"
    assert out["dog"].verdict == "care" and any("dog out of the water" in p for p in out["dog"].points)
    assert out["kids"].verdict == "care" and out["exercise"].verdict == "go"
    assert "IB Pier, Carnation Ave" in out["surf"].points[0]


def test_heat_for_dogs_and_runners():
    out = run([forecast(95, temps=[78, 88, 95, 90]), aqi(30)])
    assert out["dog"].verdict == "care" and any("paws" in p for p in out["dog"].points)
    assert out["exercise"].verdict == "care"
    assert out["dog"].best == "Coolest daylight hour left: 9 AM (78°F)."
    assert run([forecast(102), aqi(30)])["dog"].verdict == "skip"


def test_air_by_group():
    out = run([forecast(70), aqi(120)])
    assert out["exercise"].verdict == "care" and out["sensitive"].verdict == "skip" and out["dog"].verdict == "go"
    assert run([forecast(70), aqi(60)])["sensitive"].verdict == "care"
    assert run([forecast(70), aqi(160)])["exercise"].verdict == "skip"


def test_extreme_alert_overrides_everything():
    evac = hz("nws_alert", "other", "extreme", title="Evacuation Immediate", official=True)
    out = run([evac, forecast(70), aqi(20)])
    assert all(i.verdict == "skip" for a, i in out.items() if a not in ("beach", "surf") or IB.coastal)
    assert out["exercise"].points[0] == "Evacuation Immediate in effect."


def test_surf_wind_and_tides():
    tides = hz("tide_summary", "tide", details={"predictions": [
        {"t": (NOW + timedelta(hours=2)).isoformat(), "ft": 5.1, "type": "H"}]})
    out = run([forecast(70, temps=[65, 68, 70, 69], winds=[4, 9, 20, 18]), tides, aqi(20)])
    assert out["surf"].verdict == "care"
    assert out["surf"].best == "Lightest wind left: 9 AM (4 mph)."
    assert any(p.startswith("Tides: high 5.1 ft at 11 AM") for p in out["surf"].points)


def test_tide_pools_for_kids():
    low = hz("low_tide", "tide", value=-1.4, starts_at=NOW + timedelta(hours=7))
    out = run([low, forecast(70), aqi(20)])
    assert out["kids"].best == "Tide pools at 4 PM."


def test_inland_has_no_ocean_and_spanish():
    out = run([forecast(70), aqi(30)], place=RAMONA, lang="es")
    assert out["beach"].verdict == "na" and out["surf"].say == "Aquí no hay mar."
    assert out["dog"].say == "Adelante." and out["dog"].best is None
    warm = run([forecast(88, temps=[78, 84, 88, 86]), aqi(30)], place=RAMONA, lang="es")
    assert warm["dog"].best.startswith("Hora de luz más fresca: las 9 a. m.")


def test_wind_mph():
    assert wind_mph("10 mph") == 10 and wind_mph("5 to 15 mph") == 15 and wind_mph(None) is None


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.mark.parametrize("place", ["imperial_beach", "ramona"])
def test_insights_api(demo, client, place):
    r = client.get("/insights", params={"place_id": place, "lang": "es"})
    assert r.status_code == 200
    d = r.json()
    assert d["demo_mode"] is True and [a["activity"] for a in d["activities"]] == ACTIVITIES
    assert all(a["verdict"] in {"go", "care", "skip", "na"} and a["say"] for a in d["activities"])


def test_insights_api_coords(demo, client):
    assert client.get("/insights", params={"lat": 32.75, "lon": -117.25}).status_code == 200
    assert client.get("/insights", params={"lat": 34.05, "lon": -118.24}).status_code == 422


def test_overview_api(demo, client):
    d = client.get("/overview").json()
    assert len(d["places"]) == 5 and all(p["overall"] in {"green", "yellow", "red"} for p in d["places"])
    assert all(b["status"] in {"closure", "warning", "advisory"} for b in d["beaches"])


def test_warmest_hour_says_when_hotter_hours_are_left_out():
    hot = run([forecast(92, temps=[80, 86, 88, 92]), aqi(30)])["beach"]
    assert hot.best == "Warmest hour under 90°F: 11 AM (88°F)."
    mild = run([forecast(75, temps=[65, 70, 75, 72]), aqi(30)])["beach"]
    assert mild.best == "Warmest hour left: 11 AM (75°F)."
