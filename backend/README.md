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

**Demo mode:** set `DEMO_MODE=true` in `.env`. Serves saved fixtures only, no internet needed. Imperial Beach shows the "bad day" (heat advisory + beach closed + AQI 132), Rancho Bernardo is green. Every briefing has `demo_mode: true` so the app can show a "Demo data" tag. You can also add `&demo=true` to `/briefing`, `/hazards`, `/insights` or `/watch` to get the demo scenario for just that request.

## free ai (optional)

With no key, everything runs on the reviewed templates. To turn on friendlier wording and real Ask SD answers for free:

1. Get a free Groq key at https://console.groq.com/keys (no card needed). Gemini also works: https://aistudio.google.com/app/apikey
2. Put it in `.env` as `GROQ_API_KEY=...` (or `GEMINI_API_KEY=...`). On Vercel: Settings, Environment Variables, then redeploy.
3. Check `/health`: `llm.enabled` should be `true` and `llm.provider` should say `groq`.

`LLM_PROVIDER=auto` picks Groq, then Gemini, then Anthropic, whichever key is set. Warnings (high and extreme) never go through the AI.

## vercel

Live at https://safe-sd.vercel.app

Import the repo on vercel.com and set the root directory to `backend`. vercel picks up `index.py` as the fastapi entry point. On vercel the cache goes in /tmp and the scheduler is off (nothing runs between requests), so the first load after a while is a bit slower.

## endpoints

| | |
|---|---|
| `GET /briefing?place_id=imperial_beach` | briefing for a demo place |
| `GET /briefing?lat=32.71&lon=-117.16&label=Home&lang=es&activities=surf,dog` | briefing for any spot in SD county. lat/lon get rounded to 2 decimals |
| `GET /hazards?...` | same params, every hazard unfiltered (detail screen) |
| `POST /ask` | `{"question": "...", "place_id": "imperial_beach", "lang": "en"}` (or `lat`/`lon`, plus optional `demo: true`). returns `answer`, `alerts` (red level lines to show above it), `sources`, `answered_by` |
| `GET /places/presets` | the 5 demo places |
| `GET /` | web preview page |
| `GET /health` | last success / last error for each source |

activities: `beach, surf, dog, exercise, kids, sensitive`. The schema is in `app/models.py`, a sample response is `tests/fixtures/briefing_example.json`.

## how it fits together

* `app/adapters/` one file per source. raw data -> `Hazard` records
* `app/sources.py` fetching with cache + fallbacks. order: fresh cache, live fetch, last good cache (marked stale), saved fixture (marked stale). a source being down never breaks the briefing
* `app/service.py` if alerts, forecast, air or beach data is missing or stale it adds a `source_gap` hazard, so the status is at least yellow and says what's missing (`DATA_GAP`). no data is never "all clear"
* `app/rules/` severity and which advice shows. all numbers are in `thresholds.py`. no llm in here
* `app/briefing/` builds the briefing. text comes from `templates.py` (english + spanish)
* `app/briefing/llm.py` optional llm pass (see below). `app/briefing/ask.py` is Ask SD
* `app/scheduler.py` keeps the cache warm for the demo places

## AI layer

Off until a key is set (see "free ai" above: Groq, Gemini or Anthropic, picked by `LLM_PROVIDER=auto`). Without a key nothing breaks, it all runs on templates.

* **Briefing text.** Only info/low/moderate lines go to the llm, to be reworded. High and extreme lines, and the headline on red days, always stay on the reviewed templates and are never even sent. The llm gets the place label and the template lines, no coordinates and no profile. Lines it rewrote come back with `text_source: "ai"` and the briefing has `ai_written: true`, so the app can label them. `?ai=false` skips it.
* **Checked in code.** Every llm line is thrown out (template kept) if it has an unknown id, is too long, has a link or html, or has any number that wasn't in the line we sent. So it can reword "AQI 132" but can't turn it into "AQI 150".
* **Fallbacks.** 3 sec timeout for briefings, 8 for Ask SD. Any error, timeout or bad json -> templates. `/health` shows `llm.last_error`.
* **Cache.** Results are cached in sqlite keyed on the exact input, so the same briefing never costs twice.
* **Ask SD** (`POST /ask`):
  1. Emergency words ("evacuate", "drowning", "fire near me", "911", Spanish too) get a fixed "call 911 and follow AlertSanDiego" answer. No llm.
  2. With a key: the llm answers from the place's current hazards only, and has to name sources. Same number check as above. Sources it names that we didn't give it are dropped.
  3. No key, or the llm fails: a rules answer. Keywords in English and Spanish pick topics (swim -> beach water, dog -> heat + air + water, ...), and it answers with the matching template lines plus the source and time. Out of scope questions get "I don't have data on that".
  4. Red level alerts for the place come back in `alerts`, shown above the answer. One that's already in `history` isn't repeated.
  5. `history` (optional, up to 12 `{role, text}` turns) makes follow-ups work. The client keeps it, the server never stores it. The llm also sees the activity verdicts, the hourly forecast and how the other presets compare. A reply that fails the checks gets one retry.
  6. 20 questions per hour per IP (`ASK_PER_HOUR`), then 429.

## tests

```
.venv/Scripts/pip install pytest
.venv/Scripts/python -m pytest -q
```

pytest isn't in requirements.txt, so the live server doesn't install it. CI installs it on its own.

## scripts

* `scripts/probe_*.py` hit each real source and save fixtures (see docs/DATA_SOURCES.md)
* `scripts/check_llm.py` sends one test prompt to whichever AI key is set
* `tests/fixtures/demo/` holds the made-up "bad day" demo scenario, edited by hand
