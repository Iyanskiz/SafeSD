"""probe air quality. airnow needs a free key (AIRNOW_API_KEY in backend/.env).
open-meteo needs no key so it's the backup.
run: python scripts/probe_airnow.py"""
import os

from _common import PLACES, client, fail, save

AIRNOW = "https://www.airnowapi.org/aq/observation/latLong/current/"
OPEN_METEO = "https://air-quality-api.open-meteo.com/v1/air-quality"


def main():
    key = os.getenv("AIRNOW_API_KEY", "").strip()
    with client() as c:
        for name, p in PLACES.items():
            print(p["label"])
            if key:
                try:
                    r = c.get(AIRNOW, params={"format": "application/json", "latitude": p["lat"], "longitude": p["lon"],
                                              "distance": 25, "API_KEY": key})
                    r.raise_for_status()
                    obs = r.json()
                    for o in obs:
                        print(f"  airnow {o['ParameterName']}: AQI {o['AQI']} ({o['Category']['Name']}) at {o['ReportingArea']}")
                    if obs:
                        print(f"  airnow max AQI {max(o['AQI'] for o in obs)}")
                    save(f"airnow_{name}.json", obs)
                except Exception as e:
                    # don't print e, the url has the key in it
                    fail(f"airnow {name}: {type(e).__name__}")
            else:
                print("  airnow skipped, no AIRNOW_API_KEY")

            try:
                r = c.get(OPEN_METEO, params={"latitude": p["lat"], "longitude": p["lon"],
                                              "current": "us_aqi,us_aqi_pm2_5,us_aqi_ozone,pm2_5,ozone",
                                              "timezone": "America/Los_Angeles"})
                r.raise_for_status()
                cur = r.json()["current"]
                print(f"  open-meteo US AQI {cur['us_aqi']} (pm2.5 {cur['us_aqi_pm2_5']}, ozone {cur['us_aqi_ozone']}) at {cur['time']}")
                save(f"openmeteo_aq_{name}.json", r.json())
            except Exception as e:
                fail(f"open-meteo {name}: {e!r}")


if __name__ == "__main__":
    main()
