"""wildfire, quake and watch list parsing. no network: the arcgis / usgs shapes are written out here"""
from datetime import timedelta

from app.adapters import threats, watch
from app.models import Place

RAMONA = Place(id="ramona", label="Ramona", lat=33.04, lon=-116.87, tide_station="9410230", coastal=False)


def test_miles_is_roughly_right():
    # ramona to downtown san diego is about 25 miles
    assert 22 < threats.miles(33.04, -116.87, 32.72, -117.16) < 30


def test_fire_severity_by_distance_and_containment():
    assert threats.fire_severity(5, 10, 50) == "high"
    assert threats.fire_severity(20, 10, 50) == "moderate"
    assert threats.fire_severity(20, 10, 5000) == "high"
    assert threats.fire_severity(40, 10, 5000) == "low"
    assert threats.fire_severity(40, 10, 50) is None
    assert threats.fire_severity(3, 100, 50) is None  # fully contained


def test_fires_parses_arcgis_features():
    data = {"features": [
        {"attributes": {"IncidentName": "OAK RIDGE", "IncidentSize": 120, "PercentContained": 30, "IncidentTypeCategory": "WF"},
         "geometry": {"x": -116.8, "y": 33.07}},
        {"attributes": {"IncidentName": "NO GEOMETRY"}, "geometry": {}},
    ]}
    out = threats.fires(data)
    assert len(out) == 1 and out[0]["name"] == "Oak Ridge" and out[0]["acres"] == 120


def test_quake_severity():
    assert threats.quake_severity(5.2, 40, timedelta(hours=2)) == "high"
    assert threats.quake_severity(4.1, 20, timedelta(hours=2)) == "moderate"
    assert threats.quake_severity(3.2, 20, timedelta(hours=2)) == "low"
    assert threats.quake_severity(3.2, 60, timedelta(hours=2)) is None
    assert threats.quake_severity(6.5, 50, timedelta(hours=30)) is None  # too old


def test_quakes_near_filters_by_distance():
    data = {"features": [
        {"properties": {"mag": 3.0, "place": "near", "time": 1}, "geometry": {"coordinates": [-116.9, 33.0, 5]}},
        {"properties": {"mag": 6.0, "place": "alaska", "time": 1}, "geometry": {"coordinates": [-150.8, 58.4, 5]}},
    ]}
    out = threats.quakes_near(data, RAMONA)
    assert [q["where"] for q in out] == ["near"]


def test_pm25_to_aqi_matches_epa_breakpoints():
    assert watch.pm25_to_aqi(9.0) == 50
    assert watch.pm25_to_aqi(35.4) == 100
    assert watch.pm25_to_aqi(55.5) == 151


def test_links_are_bilingual():
    en, es = watch.links("en"), watch.links("es")
    assert len(en) == len(es) >= 5
    assert all(l.url.startswith("https://") for l in en)
    assert en[0].title != es[0].title
