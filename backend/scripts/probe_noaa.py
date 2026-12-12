"""probe noaa co-ops tide predictions for both stations.
also looks at the next 12 months of high tides to sanity check KING_TIDE_FT.
run: python scripts/probe_noaa.py"""
from datetime import date, timedelta

from _common import client, fail, save

URL = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
STATIONS = {"9410230": "La Jolla", "9410170": "San Diego Bay"}


def predictions(c, station, begin, end):
    r = c.get(URL, params={"product": "predictions", "datum": "MLLW", "station": station, "time_zone": "lst_ldt",
                           "units": "english", "interval": "hilo", "format": "json", "application": "SafeSD",
                           "begin_date": begin.strftime("%Y%m%d"), "end_date": end.strftime("%Y%m%d")})
    r.raise_for_status()
    data = r.json()
    if "error" in data:
        raise RuntimeError(data["error"])
    return data


def main():
    today = date.today()
    with client() as c:
        for sid, name in STATIONS.items():
            print(f"{name} ({sid})")
            try:
                data = predictions(c, sid, today, today + timedelta(days=2))
                for p in data["predictions"]:
                    print(f"  {p['t']}  {p['type']}  {float(p['v']):.2f} ft")
                save(f"noaa_tides_{sid}.json", data)

                # noaa caps hilo requests at a year
                year = predictions(c, sid, today, today + timedelta(days=364))["predictions"]
                highs = sorted((float(p["v"]), p["t"]) for p in year if p["type"] == "H")
                lows = sorted((float(p["v"]), p["t"]) for p in year if p["type"] == "L")
                print(f"  next 12 months: top highs {[f'{v:.2f} {t[:10]}' for v, t in highs[-5:]]}")
                print(f"  highs >= 6.5 ft: {sum(v >= 6.5 for v, _ in highs)}, >= 7.0 ft: {sum(v >= 7.0 for v, _ in highs)}")
                print(f"  lowest lows {[f'{v:.2f} {t[:10]}' for v, t in lows[:3]]}, lows <= -1.0 ft: {sum(v <= -1.0 for v, _ in lows)}")
            except Exception as e:
                fail(f"{sid}: {e!r}")


if __name__ == "__main__":
    main()
