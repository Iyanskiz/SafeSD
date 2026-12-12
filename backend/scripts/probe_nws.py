"""probe nws: points -> hourly forecast, plus active alerts for each demo place.
run: python scripts/probe_nws.py"""
from datetime import datetime

from _common import PLACES, client, fail, save

BASE = "https://api.weather.gov"


def main():
    with client() as c:
        for key, p in PLACES.items():
            print(f"{p['label']}")
            try:
                pts = c.get(f"{BASE}/points/{p['lat']},{p['lon']}", headers={"Accept": "application/geo+json"})
                pts.raise_for_status()
                props = pts.json()["properties"]
                print(f"  grid {props['gridId']} {props['gridX']},{props['gridY']}  zone {props['forecastZone'].rsplit('/', 1)[-1]}")
                save(f"nws_points_{key}.json", pts.json())

                hourly = c.get(props["forecastHourly"])
                hourly.raise_for_status()
                h = hourly.json()
                periods = h["properties"]["periods"]
                # only keep 2 days so the fixtures stay small
                h["properties"]["periods"] = periods[:48]
                today = datetime.fromisoformat(periods[0]["startTime"]).date()
                temps = [x["temperature"] for x in periods if datetime.fromisoformat(x["startTime"]).date() == today]
                print(f"  hourly: {len(periods)} periods, today's max {max(temps)}F")
                save(f"nws_hourly_{key}.json", h)

                alerts = c.get(f"{BASE}/alerts/active", params={"point": f"{p['lat']},{p['lon']}"})
                alerts.raise_for_status()
                events = [f["properties"]["event"] for f in alerts.json()["features"]]
                print(f"  alerts: {events or 'none'}")
                save(f"nws_alerts_{key}.json", alerts.json())
            except Exception as e:
                fail(f"{key}: {e!r}")

        # sd is usually calm so grab all of CA too, gives real alert shapes for tests
        print("California-wide alerts (sample shapes)")
        try:
            ca = c.get(f"{BASE}/alerts/active", params={"area": "CA"})
            ca.raise_for_status()
            feats = ca.json()["features"]
            print(f"  {len(feats)} alerts: {sorted({f['properties']['event'] for f in feats})}")
            save("nws_alerts_ca_sample.json", ca.json())
        except Exception as e:
            fail(f"CA alerts: {e!r}")


if __name__ == "__main__":
    main()
