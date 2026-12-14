"""builds the DEMO_MODE "bad day" scenario in tests/fixtures/demo/ from the real fixtures.
imperial beach: heat advisory + 92F + AQI 132, plus the real county closures from dec 11.
rancho bernardo: no alerts so it shows green. everything else falls back to the real fixtures.
run: python scripts/make_demo_fixtures.py"""
import copy
import json
from datetime import datetime, timedelta

from _common import FIXTURES

DEMO = FIXTURES / "demo"
DAY = datetime.fromisoformat("2026-12-11T00:00:00-08:00")


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def write(name, data):
    DEMO.mkdir(exist_ok=True)
    (DEMO / name).write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"  wrote demo/{name}")


def main():
    write("scenario.json", {"name": "bad day", "now": "2026-12-11T11:00:00-08:00",
                            "notes": "made up heat + bad air at imperial beach for the demo. beach closures are real (dec 11 2026)."})

    # heat advisory, built off a real nws alert so the shape is right
    real = load("nws_alerts_ramona.json")
    feat = copy.deepcopy(real["features"][0])
    p = feat["properties"]
    p.update({
        "id": "urn:oid:safesd.demo.heat-advisory.imperial-beach",
        "@id": "https://api.weather.gov/alerts/urn:oid:safesd.demo.heat-advisory.imperial-beach",
        "areaDesc": "San Diego County Coastal Areas", "event": "Heat Advisory", "severity": "Moderate",
        "certainty": "Likely", "urgency": "Expected", "messageType": "Alert", "status": "Actual",
        "sent": "2026-12-11T03:00:00-08:00", "effective": "2026-12-11T03:00:00-08:00",
        "onset": "2026-12-11T10:00:00-08:00", "ends": "2026-12-11T20:00:00-08:00", "expires": "2026-12-11T20:00:00-08:00",
        "headline": "DEMO DATA: Heat Advisory issued December 11 at 3:00AM PST until December 11 at 8:00PM PST by NWS San Diego CA",
        "description": "DEMO DATA, not a real alert.\n\n* WHAT...Hot conditions with temperatures up to 92 expected.\n\n"
                       "* WHERE...San Diego County Coastal Areas.\n\n* WHEN...From 10 AM to 8 PM PST Thursday.\n\n"
                       "* IMPACTS...Hot temperatures may cause heat illnesses.",
        "instruction": "Drink plenty of fluids, stay in an air-conditioned room, stay out of the sun, and check up on relatives and neighbors.",
    })
    feat["id"] = p["@id"]
    write("nws_alerts_imperial_beach.json", {**{k: v for k, v in real.items() if k != "features"}, "features": [feat]})
    write("nws_alerts_rancho_bernardo.json", {**{k: v for k, v in real.items() if k != "features"}, "features": []})

    # hot hourly forecast, peaks at 92 at 2pm
    hourly = load("nws_hourly_imperial_beach.json")
    template = hourly["properties"]["periods"][0]
    periods = []
    for i in range(48):
        start = DAY + timedelta(hours=i)
        hour = start.hour
        temp = 92 - abs(14 - hour) * 2 if 8 <= hour <= 20 else 72
        periods.append({**template, "number": i + 1, "startTime": start.isoformat(),
                        "endTime": (start + timedelta(hours=1)).isoformat(), "temperature": temp,
                        "isDaytime": 6 <= hour < 18, "shortForecast": "Sunny" if 7 <= hour < 17 else "Clear"})
    hourly["properties"]["periods"] = periods
    write("nws_hourly_imperial_beach.json", hourly)

    aq = load("openmeteo_aq_imperial_beach.json")
    aq["current"].update({"time": "2026-12-11T11:00", "us_aqi": 132, "us_aqi_pm2_5": 132, "us_aqi_ozone": 61})
    write("openmeteo_aq_imperial_beach.json", aq)


if __name__ == "__main__":
    main()
