"""adapters parse the real saved responses"""
from datetime import datetime, timezone

from app.adapters import airnow, beach_water, noaa_tides, nws
from app.places import PRESETS_BY_ID
from app.sources import SourceResult
from conftest import load

NOW = datetime(2026, 12, 11, 19, 0, tzinfo=timezone.utc)  # 11 AM in san diego, the day fixtures were saved
IB = PRESETS_BY_ID["imperial_beach"]
LJ = PRESETS_BY_ID["la_jolla_shores"]
RAMONA = PRESETS_BY_ID["ramona"]


def res(data):
    return SourceResult(data, NOW, False, "fixture")


def test_nws_real_ca_alerts_all_parse():
    data = load("nws_alerts_ca_sample.json")
    hz = nws.alerts_to_hazards(data, IB, res(data), NOW)
    assert hz, "expected some active CA alerts in the sample"
    events = {h.title for h in hz}
    assert len(events) == len(hz)  # one per event after dedupe
    for h in hz:
        assert h.kind == "nws_alert" and h.is_official_alert and h.source == "NWS"
        assert h.severity in {"info", "low", "moderate", "high", "extreme"}


def test_nws_ramona_wind_advisory():
    data = load("nws_alerts_ramona.json")
    hz = nws.alerts_to_hazards(data, RAMONA, res(data), NOW)
    assert [h.title for h in hz] == ["Wind Advisory"]
    assert hz[0].type == "wind" and hz[0].severity == "moderate"  # gusts up to 55, under the high cutoff


def test_nws_skips_expired_and_cancelled():
    data = load("nws_alerts_ramona.json")
    later = datetime(2026, 12, 20, tzinfo=timezone.utc)
    assert nws.alerts_to_hazards(data, RAMONA, res(data), later) == []
    data["features"][0]["properties"]["messageType"] = "Cancel"
    assert nws.alerts_to_hazards(data, RAMONA, res(data), NOW) == []


def test_nws_hourly_today_only():
    data = load("nws_hourly_imperial_beach.json")
    [h] = nws.hourly_to_hazards(data, IB, res(data), NOW)
    assert h.kind == "forecast_temp" and h.unit == "F" and h.severity == "info"
    # a different day's fixture shouldn't show up as today's forecast
    assert nws.hourly_to_hazards(data, IB, res(data), datetime(2027, 1, 5, tzinfo=timezone.utc)) == []


def test_open_meteo():
    data = load("openmeteo_aq_imperial_beach.json")
    [h] = airnow.air_to_hazards(data, "Open-Meteo", IB, res(data))
    assert h.value == data["current"]["us_aqi"] and h.source == "Open-Meteo"
    assert "model estimate" in h.summary


def test_airnow_shape():
    data = [{"ParameterName": "O3", "AQI": 40, "ReportingArea": "San Diego"},
            {"ParameterName": "PM2.5", "AQI": 132, "ReportingArea": "San Diego"},
            {"ParameterName": "PM10", "AQI": -1, "ReportingArea": "San Diego"}]
    [h] = airnow.air_to_hazards(data, "AirNow", IB, res(data))
    assert h.value == 132 and h.severity == "moderate" and h.details["pollutant"] == "PM2.5"
    assert airnow.air_to_hazards([], "AirNow", IB, res([])) == []


def test_tides_real_fixture():
    data = load("noaa_tides_9410170.json")
    hz = noaa_tides.tides_to_hazards(data, IB, res(data), NOW)
    kinds = [h.kind for h in hz]
    assert kinds == ["tide_summary"]  # dec 11 had no king tide or very low tide
    assert len(hz[0].details["predictions"]) == 4


def test_tides_flags_king_and_low():
    data = {"predictions": [{"t": "2026-12-11 08:10", "v": "7.45", "type": "H"},
                            {"t": "2026-12-11 15:40", "v": "-1.6", "type": "L"}]}
    hz = {h.kind: h for h in noaa_tides.tides_to_hazards(data, IB, res(data), NOW)}
    assert hz["king_tide"].severity == "moderate" and hz["king_tide"].value == 7.45
    assert hz["low_tide"].severity == "info" and hz["low_tide"].value == -1.6


def test_beach_imperial_beach_closed():
    data = load("county_beach_status.json")
    hz = beach_water.beach_to_hazards(data, IB, res(data), NOW)
    [h] = hz
    assert h.kind == "beach_closure" and h.severity == "high"
    assert h.details["sites"][0] == "Imperial Beach Pier"  # closest first


def test_beach_la_jolla_advisory():
    data = load("county_beach_status.json")
    [h] = beach_water.beach_to_hazards(data, LJ, res(data), NOW)
    assert h.kind == "beach_advisory" and h.severity == "moderate"
    assert set(h.details["sites"]) == {"La Jolla Cove", "Children's Pool"}


def test_beach_old_data_goes_info():
    data = load("county_beach_status.json")
    later = datetime(2026, 12, 25, tzinfo=timezone.utc)
    [h] = beach_water.beach_to_hazards(data, IB, res(data), later)
    assert h.severity == "info" and h.details["data_age_days"] > 7


def test_beach_inland_nothing():
    data = load("county_beach_status.json")
    assert beach_water.beach_to_hazards(data, RAMONA, res(data), NOW) == []


def test_far_away_place_gets_no_preset_fixture():
    from app.models import Place
    from app.places import preset_fixture
    assert preset_fixture("nws_alerts", IB) == "nws_alerts_imperial_beach.json"
    oceanside = Place(id="x", label="Oceanside", lat=33.2, lon=-117.38, tide_station="9410230")
    assert preset_fixture("nws_alerts", oceanside) is None


def test_beach_stale_edge_is_consistent():
    # just past 7 days: severity and advice have to agree
    from datetime import timedelta
    from app.rules import engine
    data = load("county_beach_status.json")
    as_of = datetime.fromisoformat(data["last_update"].replace("Z", "+00:00"))
    [h] = beach_water.beach_to_hazards(data, IB, res(data), as_of + timedelta(days=7, minutes=30))
    assert h.severity == "info" and h.details["data_stale"]
    assert engine.advice_for(h, {"surf"}) == "BEACH_LAST_TESTED"
