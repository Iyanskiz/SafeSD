# SafeSD backend

FastAPI. Pulls NWS, air quality, NOAA tides and County beach data, scores it with fixed rules, and returns one briefing per place.

## run it

```
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
cp .env.example .env
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

Then open http://localhost:8000 for a quick web preview of the briefing, or http://localhost:8000/docs for the api.

For the phone on the same wifi: `--host 0.0.0.0` and use your laptop's IP in the app.

**Demo mode:** set `DEMO_MODE=true` in `.env`. Serves saved fixtures only, no internet needed. Imperial Beach shows the "bad day" (heat advisory + beach closed + AQI 132), Rancho Bernardo is green. Every briefing has `demo_mode: true` so the app can show a "Demo data" tag. You can also add `&demo=true` to `/briefing` or `/hazards` to get the demo scenario for just that request.

## vercel

Live at https://safe-sd.vercel.app

Import the repo on vercel.com and set the root directory to `backend`. vercel picks up `index.py` as the fastapi entry point. On vercel the cache goes in /tmp and the scheduler is off (nothing runs between requests), so the first load after a while is a bit slower.

## endpoints

| | |
|---|---|
| `GET /briefing?place_id=imperial_beach` | briefing for a demo place |
| `GET /briefing?lat=32.71&lon=-117.16&label=Home&lang=es&activities=surf,dog` | briefing for any spot in SD county. lat/lon get rounded to 2 decimals |
| `GET /hazards?...` | same params, every hazard unfiltered (detail screen, Ask SD) |
| `GET /places/presets` | the 5 demo places |
| `GET /` | web preview page |
| `GET /health` | last success / last error for each source |

activities: `beach, surf, dog, exercise, kids, sensitive`. The schema is in `app/models.py`, a sample response is `tests/fixtures/briefing_example.json`.

## how it fits together

* `app/adapters/` one file per source. raw data -> `Hazard` records
* `app/sources.py` fetching with cache + fallbacks. order: fresh cache, live fetch, last good cache (marked stale), saved fixture (marked stale). a source being down never breaks the briefing
* `app/rules/` severity and which advice shows. all numbers are in `thresholds.py`. no llm in here
* `app/briefing/` builds the briefing. text comes from `templates.py` (english + spanish). the llm layer goes on top of this later, but only for low/moderate lines
* `app/scheduler.py` keeps the cache warm for the demo places

## tests

```
.venv/Scripts/python -m pytest -q
```

## scripts

* `scripts/probe_*.py` hit each real source and save fixtures (see docs/DATA_SOURCES.md)
* `scripts/make_demo_fixtures.py` rebuilds the demo scenario in `tests/fixtures/demo/`
