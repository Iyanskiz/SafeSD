# SafeSD: Claude Code Handoff

> Working name: **SafeSD** (rename anytime, it is one constant in the code).
> Owner: Iyan (Sigma) Shivshankar. Purpose: working MVP to demo at a Prometheus AI internship interview in San Diego.
> Timebox: about 2 weeks. Priority order: works live in the demo > looks clean > feature count.

---

## 0. Instructions for Claude Code (read first)

* Build in the phases in Section 12, one at a time. Do not start a phase until the previous one runs end to end.
* **Verify every external endpoint before building on it.** Several URLs below came from research that was not re-checked. For each data source, first write a tiny script in `backend/scripts/probe_<source>.py` that calls it, prints the raw response shape, and saves a sample to `backend/tests/fixtures/`. If an endpoint is dead or different, adapt and note it in `docs/DATA_SOURCES.md`.
* Every data source must have a **fixture fallback**. If the live call fails, the app still works using the last cached value or the fixture, clearly labeled as stale. The interview demo must never crash because an agency site is down.
* Keep the safety logic **deterministic in code**. The LLM only rewrites structured results into plain language and translates them. It never decides severity.
* Ask the owner before adding paid services, new API keys, or anything that sends SMS.
* Use TypeScript on mobile, type hints plus Pydantic on backend. Write tests for the rules engine.

---

## 1. Product summary

**One line:** an AI app that combines San Diego's beach, heat, fire, air quality and flood alerts into one personalized daily briefing, so people know what's safe and what to do today.

**Problem:** San Diego hazard info is split across many agencies and sites (NWS, County DEH beach water quality, AirNow, NOAA tides, CAL FIRE, SDG&E, AlertSanDiego). Each covers one hazard, none is personalized, few give a plain "what should I do today" answer, and sewage and beach closure info is especially scattered.

**Solution:** a briefing layer on top of official sources. It is not a replacement for official alerts. It pulls the data, scores it with clear rules, and gives each user one short answer for their places and their life (surfer, dog owner, senior, parent).

**Pitch line:** "San Diego has a dozen agencies warning you about a dozen things. SafeSD is the one app that tells you what to do today."

---

## 2. MVP scope

### In scope (the 5 MVP features)
1. **Morning "Should I?" briefing.** The core feature. One card with an overall status (green, yellow, red) plus 1 to 5 short lines of advice, built from features 2 to 5.
2. **NWS alerts.** Heat advisories and warnings, flash flood, red flag (fire weather), high surf, rip current, beach hazards, wind. Plus hourly temperature from the NWS forecast.
3. **Air quality.** Current AQI from AirNow for the user's location.
4. **Tides and king tide flooding.** NOAA tide predictions, flagging unusually high tides.
5. **Beach water quality.** County and state bacteria advisories and closures, always labeled with data age.

### Also in MVP (small, high value)
* **Saved places:** Home, Work, School, plus any custom place (for example "Grandma's house"), each with its own briefing.
* **Profile toggles:** surfer or swimmer, dog owner, senior or health sensitive, parent of young kids, runner or outdoor exerciser. These change which advice lines show.
* **Ask SD chatbot:** answers questions using only the current briefing data for the selected place.
* **Spanish toggle:** English and Spanish for the MVP.
* **Offline cache:** last briefing stored on the device and shown with a "last updated" time.
* **Push notification:** a morning briefing push at a user chosen time, plus an immediate push when a new red level alert appears.

### Out of scope for MVP (roadmap only, mention in pitch)
* Rip current detection from webcams (needs ML plus unclear webcam usage rights; use NWS rip current statements instead)
* Bluff collapse alerts (no live data feed exists)
* SDG&E power shutoff (PSPS) alerts (no public API, scraping is fragile)
* Evacuation zones and routing (Genasys has no documented public feed)
* Sewage forecasting / prediction model (needs more data; MVP shows current advisories only)
* Senior heat check-in calls/SMS (safety critical, needs reliability we cannot promise in 2 weeks)
* ShadeRoute walking directions, community reports, wildfire risk score, brush clearance scanner
* More languages (Tagalog, Vietnamese, Arabic, Chinese), SMS delivery via Twilio

---

## 3. Users and core flows

### Personas (use in demo)
* **Maria, Imperial Beach parent:** cares about beach water quality and heat for her kids.
* **Dev, La Jolla surfer:** cares about surf, rip currents, water quality, tides.
* **Frank, 74, Ramona:** cares about heat and air quality, uses large text.

### Flow A: first launch / onboarding (under 60 seconds)
1. Welcome screen: what the app does, plus a privacy line: "Your location stays on your phone. We never sell data."
2. Language pick: English or Español.
3. Location: "Use my location" (expo-location, foreground only) OR type a ZIP OR pick a neighborhood from a list.
4. "What do you do outside?" multi select chips: Beach / swim, Surf, Dog walks, Running / outdoor exercise, Young kids, Senior or health sensitive.
5. Morning briefing time (default 7:00 AM), allow notifications.
6. Land on Home with the briefing.

### Flow B: daily use
1. Push at 7:00 AM: "Today in Rancho Bernardo: 🟡 Hot afternoon, air is good. Tap for details."
2. Home shows the briefing card for the active place, swipe or tab to other places.
3. Tap any line to see details: source, raw value, fetched time, link to official source.

### Flow C: ask a question
1. Ask tab, type or tap a suggestion ("Is it safe to swim at Imperial Beach today?").
2. Answer uses only current data, cites sources and times, and says when data is missing or stale.

---

## 4. Architecture

```
Expo app (iOS/Android/Web)
   |  HTTPS JSON
FastAPI backend
   |-- Scheduler (APScheduler) polls sources on intervals
   |-- Adapters: nws, airnow, noaa_tides, beach_water
   |-- Normalizer -> Hazard records (one schema)
   |-- Rules engine -> severity + advice codes (deterministic)
   |-- Briefing builder -> structured briefing JSON
   |-- LLM layer -> plain language text + translation (cached)
   |-- SQLite (dev) / Postgres (deploy)
```

### Tech stack
**Mobile**
* Expo (latest SDK), React Native, TypeScript, Expo Router
* `expo-location` (foreground only), `expo-notifications`, `expo-sqlite` or AsyncStorage for offline cache
* State: Zustand (simple) or React Query for server data (preferred: React Query with persistence)
* i18n: `i18next` + `react-i18next`, strings in `mobile/locales/en.json` and `es.json`
* Styling: plain StyleSheet or NativeWind, keep it simple and high contrast

**Backend**
* Python 3.11+, FastAPI, Uvicorn, httpx (async), Pydantic v2
* APScheduler for polling jobs
* SQLAlchemy or SQLModel, SQLite locally, Postgres when deployed
* pytest for tests
* LLM: provider configurable through env. Default Anthropic Claude API (`LLM_PROVIDER=anthropic`, `LLM_MODEL=claude-haiku-5-5` for cheap fast summaries). Keep an interface so OpenAI or a local model can swap in.

**Deploy (stretch, after local demo works)**
* Backend: Render, Fly.io, or Railway
* App: Expo Go via QR code for the interview (no app store needed). Optional Expo web build as a backup on a laptop.

---

## 5. Repository layout

```
safesd/
  README.md
  docs/
    DATA_SOURCES.md        # verified endpoints, notes, sample responses
    DEMO_SCRIPT.md
  backend/
    app/
      main.py              # FastAPI app, routers
      config.py            # env settings (pydantic-settings)
      models.py            # Pydantic schemas (Hazard, Briefing, etc.)
      db.py
      scheduler.py
      adapters/
        nws.py
        airnow.py
        noaa_tides.py
        beach_water.py
      rules/
        engine.py          # severity + advice codes
        thresholds.py      # all numbers in one place
      briefing/
        builder.py
        llm.py             # summarize + translate, with cache
        templates.py       # pre-reviewed text for red level alerts
      routers/
        briefing.py
        hazards.py
        ask.py
        places.py
        health.py
    scripts/
      probe_nws.py
      probe_airnow.py
      probe_noaa.py
      probe_beach.py
    tests/
      fixtures/            # saved real responses for each source
      test_rules.py
      test_briefing.py
    requirements.txt
    .env.example
  mobile/
    app/                   # Expo Router screens
      _layout.tsx
      index.tsx            # Home / briefing
      ask.tsx
      places.tsx
      settings.tsx
      onboarding/...
      detail/[hazardId].tsx
    components/
      BriefingCard.tsx
      StatusBadge.tsx      # color + icon + text, never color alone
      HazardRow.tsx
      SourceFooter.tsx
    lib/
      api.ts
      cache.ts
      notifications.ts
      location.ts
    locales/
      en.json
      es.json
    app.json
    package.json
```

---

## 6. Data sources (verify each one first)

| Feature | Source | Endpoint / URL | Key needed | Update rate | Format | Notes |
|---|---|---|---|---|---|---|
| Alerts (heat, flash flood, red flag, high surf, rip current, beach hazard, wind) | NWS API | `https://api.weather.gov/alerts/active?point={lat},{lon}` | No, but a `User-Agent` header with app name and contact email is **required** | Event driven | GeoJSON | Poll every 5 to 10 min, cache. NWS asks no more than every 30 sec. |
| Hourly forecast / temperature | NWS API | `https://api.weather.gov/points/{lat},{lon}` then follow `properties.forecastHourly` | No (User-Agent) | Hourly | GeoJSON | Cache the points lookup per place, it rarely changes. |
| Air quality | AirNow API | `https://www.airnowapi.org/aq/observation/latLong/current/?format=application/json&latitude={lat}&longitude={lon}&distance=25&API_KEY={key}` | Free key from docs.airnowapi.org | Hourly | JSON | Returns one object per pollutant; use the max AQI. |
| Tides / king tides | NOAA CO-OPS | `https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=predictions&datum=MLLW&station={id}&time_zone=lst_ldt&units=english&interval=hilo&format=json&begin_date={YYYYMMDD}&end_date={YYYYMMDD}` | No | Predictions are fixed; observations every 6 min | JSON | Stations: La Jolla `9410230`, San Diego Bay `9410170`. Pick nearest to the place. |
| Beach water quality (county) | County DEH Beach & Bay | `https://cosdapps.sandiegocounty.gov/sdbeachinfo/` | No | Weekdays; sampling mostly weekly | Web app, no known API | Needs scraping or a data request to DEH. Scrape politely (once every few hours), cache, label age. |
| Beach water quality (state) | data.ca.gov CKAN | Dataset "Beach Water Quality Monitoring Results: Bacteria", CKAN DataStore API `https://data.ca.gov/api/3/action/datastore_search?resource_id={id}&q=San Diego` | No | Periodic | CSV / JSON | Find the resource_id in the probe script. Good fallback if the county scrape breaks. |
| Tijuana River sewage context | County DEH resources page links a Tijuana River Valley Sewage Crisis Environmental Dashboard; Surfrider, San Diego Coastkeeper | Dashboards | Varies | Varies | No known API | MVP: link out from beach details. Roadmap: forecasting. |
| Fire incidents (stretch) | CAL FIRE incidents, NIFC/WFIGS ArcGIS, NASA FIRMS | `https://www.fire.ca.gov/incidents`, FIRMS needs free key | Mostly no | Minutes to hourly | GeoJSON / ArcGIS REST | Stretch only: show "active fire within X miles." |
| Ocean / surf (stretch) | CDIP / Scripps Pier | `https://cdip.ucsd.edu` | No | About 30 min | THREDDS / netCDF / text | Prefer NWS surf zone and rip current statements for safety messaging. |
| Cooling centers (stretch) | County / City open data, `data.sandiego.gov` | Static datasets | No | Static / seasonal | CSV / GeoJSON | Roadmap for heat features. |

**Sources with no public API (do not build in MVP):** SDG&E PSPS and outages, Genasys Protect / AlertSanDiego evacuation feeds, bluff collapse, webcams (usage rights unclear).

### Demo places (approximate coordinates, verify)
| Place | Lat | Lon | Nearest tide station |
|---|---|---|---|
| Imperial Beach | 32.5795 | -117.1336 | 9410170 |
| La Jolla Shores | 32.8577 | -117.2570 | 9410230 |
| Mission Beach | 32.7707 | -117.2522 | 9410230 |
| Rancho Bernardo | 33.0195 | -117.0759 | 9410230 |
| Ramona | 33.0420 | -116.8681 | 9410230 |

---

## 7. Data model

### Hazard (normalized record, every adapter outputs this)
```python
class Hazard(BaseModel):
    id: str                    # stable hash of source + source_id
    type: Literal["heat", "flood", "fire_weather", "surf", "rip_current",
                  "beach_hazard", "wind", "air_quality", "tide",
                  "water_quality", "other"]
    severity: Literal["info", "low", "moderate", "high", "extreme"]  # set by rules engine
    title: str                 # short, from source
    summary: str               # raw source text, trimmed
    area: str                  # human area name, e.g. "Imperial Beach"
    geometry: dict | None      # GeoJSON if available
    starts_at: datetime | None
    ends_at: datetime | None
    value: float | None        # e.g. AQI 132, tide 6.9 ft
    unit: str | None
    source: str                # "NWS", "AirNow", "NOAA CO-OPS", "SD County DEH", "data.ca.gov"
    source_url: str
    fetched_at: datetime
    is_stale: bool             # true if older than source max age
    is_official_alert: bool    # true for NWS / agency issued alerts
```

### Place
```python
class Place(BaseModel):
    id: str
    label: str                 # "Home", "Grandma's house"
    lat: float                 # stored rounded to ~1 km on server (2 decimals)
    lon: float
    tide_station: str
```

### Profile (stored on device; sent per request, not stored server side)
```python
class Profile(BaseModel):
    language: Literal["en", "es"] = "en"
    activities: list[Literal["beach", "surf", "dog", "exercise", "kids", "sensitive"]] = []
```

### Briefing (what the app renders)
```python
class BriefingItem(BaseModel):
    hazard_id: str
    severity: str
    advice_code: str           # e.g. "AQI_SENSITIVE_LIMIT_OUTDOOR"
    text: str                  # final plain language line (LLM or template)

class Briefing(BaseModel):
    place_label: str
    overall: Literal["green", "yellow", "red"]
    headline: str              # one sentence
    items: list[BriefingItem]  # max 5, sorted by severity
    sources: list[dict]        # [{name, url, fetched_at}]
    generated_at: datetime
    language: str
    any_stale: bool
    disclaimer: str            # "Not a replacement for official alerts. Call 911 in an emergency."
```

---

## 8. Rules engine (deterministic, all numbers in `thresholds.py`)

Severity order: info < low < moderate < high < extreme. Overall status: any high or extreme = **red**, any moderate = **yellow**, else **green**.

### NWS alerts
Map NWS `event` field:
* **extreme:** Excessive Heat Warning / Extreme Heat Warning, Flash Flood Warning, Fire Warning, any Evacuation event
* **high:** Heat Advisory, Red Flag Warning, High Surf Warning, Flood Warning, Wind Advisory with gusts high, Rip Current Statement
* **moderate:** Flood Advisory, Flash Flood Watch, Fire Weather Watch, High Surf Advisory, Beach Hazards Statement, Heat Watch
* **low/info:** other statements
Also respect NWS `severity` field (Extreme/Severe/Moderate/Minor) and take the higher of the two mappings. Unknown events default to moderate and are logged.

### Temperature (from hourly forecast, max for today)
* ≥ 100°F: high
* 90 to 99°F: moderate
* 85 to 89°F: low (only shown to `sensitive`, `kids`, `dog`, `exercise`)

### Air quality (EPA AQI categories)
* 0 to 50 Good: info
* 51 to 100 Moderate: low (shown to `sensitive`)
* 101 to 150 Unhealthy for Sensitive Groups: moderate
* 151 to 200 Unhealthy: high
* 201+ Very Unhealthy / Hazardous: extreme

### Tides
* High tide ≥ `KING_TIDE_FT` (default 6.5 ft MLLW, configurable; verify typical San Diego king tide heights): moderate, with the time of the peak
* Lowest low tide ≤ -1.0 ft: info ("great tide pooling at 4:12 PM")

### Beach water quality
* Closure: high
* Advisory / warning posted: moderate
* Data older than 7 days: show as info with "last tested on {date}"
* Shown only if place is coastal or profile includes `beach`, `surf`, `dog`, `kids`

### Advice codes (examples, one code per situation, text comes from templates/LLM)
`HEAT_AVOID_MIDDAY`, `HEAT_PET_PAVEMENT`, `HEAT_CHECK_ON_SENIORS`, `AQI_SENSITIVE_LIMIT_OUTDOOR`, `AQI_EVERYONE_LIMIT_OUTDOOR`, `BEACH_CLOSED_NO_SWIM`, `BEACH_ADVISORY_AVOID_WATER`, `RIP_CURRENT_SWIM_NEAR_LIFEGUARD`, `HIGH_SURF_STAY_OFF_ROCKS`, `KING_TIDE_LOW_STREETS`, `FLASH_FLOOD_AVOID_CANYONS`, `RED_FLAG_NO_SPARKS`, `ALL_CLEAR`.

Profile filtering: each advice code has a list of activities it applies to (or `all`). Severity high/extreme always shows regardless of profile.

**Tests required:** table driven tests in `test_rules.py` covering every threshold boundary and every NWS event mapping above.

---

## 9. AI layer

### Daily briefing text
* Input: the structured `Briefing` (items with severity, advice_code, value, source, times) and the user's language. No personal data, no exact coordinates, only place label.
* Model task: write a one sentence headline plus one short line per item, plain language, 8th grade reading level, no exaggeration.
* For **high or extreme** items, do NOT use the LLM. Use pre-reviewed templates from `templates.py` in both English and Spanish, filled with values. LLM translations of safety text can be wrong.
* Cache output by `(place_rounded, language, profile_hash, data_hash)` so repeated requests cost nothing.
* If the LLM call fails or times out (3 sec), fall back to templates for every item.

System prompt (starting point):
```
You write short, calm safety briefings for San Diego residents.
Use ONLY the JSON provided. Do not add facts, numbers, or places that are not in it.
If a source is marked stale or missing, say so plainly.
Do not change any severity. Do not give medical or evacuation instructions beyond what the data says.
Output JSON: {"headline": str, "lines": [{"hazard_id": str, "text": str}]}
Each line under 20 words. Language: {language}.
```

### Ask SD chatbot
* Endpoint receives the question + place id + language.
* Context passed to model: current hazards JSON for that place, with sources and fetched times. Simple retrieval, no vector DB needed.
* Rules in system prompt: answer only from context, cite the source name and time, say "I don't have data on that" when outside context, and for emergencies say "Follow official alerts from AlertSanDiego and call 911."
* Refuse to make medical or evacuation decisions beyond official guidance.
* Rate limit per device (for example 20 questions per hour).

---

## 10. Backend API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Status of each source: last success time, last error |
| GET | `/briefing?lat=&lon=&lang=&activities=` | Full briefing for a location (lat/lon rounded server side to 2 decimals) |
| GET | `/hazards?lat=&lon=` | Raw normalized hazards, for the detail screen |
| POST | `/ask` | `{question, lat, lon, lang}` returns `{answer, sources}` |
| GET | `/places/presets` | Demo places list |

### Scheduler jobs
* NWS alerts: every 5 min for each preset place plus recently requested rounded locations
* NWS hourly forecast: every 60 min
* AirNow: every 60 min
* NOAA tides: once a day (predictions), cache 3 days ahead
* Beach water: every 3 hours, polite scrape with timeout and User-Agent
* Every job: on failure keep last good data, mark `is_stale` when past max age, log error, never crash

### Env vars (`.env.example`)
```
APP_NAME=SafeSD
CONTACT_EMAIL=you@example.com          # used in NWS User-Agent
AIRNOW_API_KEY=
LLM_PROVIDER=anthropic
LLM_MODEL=claude-haiku-5-5
ANTHROPIC_API_KEY=
DATABASE_URL=sqlite:///./safesd.db
KING_TIDE_FT=6.5
DEMO_MODE=false                       # true = serve fixtures only, for a guaranteed demo
```

**DEMO_MODE matters:** with `DEMO_MODE=true` the backend serves saved fixtures, including one prepared "bad day" scenario (heat advisory + beach closure at Imperial Beach + AQI 132) so the demo always shows interesting output even on a calm day. The UI must show a small "Demo data" tag when this is on, so nothing is misrepresented.

---

## 11. Mobile app screens

1. **Onboarding** (Flow A in Section 3)
2. **Home / Briefing**
   * Place switcher at top (chips or swipe)
   * Big status badge: icon + color + word ("Caution"), never color alone
   * Headline sentence
   * Up to 5 hazard rows: icon, one line text, severity label
   * Footer: "Updated 7:02 AM · Sources: NWS, AirNow, NOAA, County DEH" + disclaimer
   * Pull to refresh; if offline, show cached briefing with "Offline, showing data from 6:58 AM"
3. **Hazard detail:** raw value, official text, start/end, fetched time, "Open official source" link
4. **Ask SD:** chat UI, 3 suggested questions, answers show source chips
5. **Places:** add, rename, delete places; add by current location, ZIP, or map pin
6. **Settings:** language, activities, briefing time, large text toggle, privacy page, about / data sources page

### Notifications
* Daily local scheduled notification at the chosen time. On tap, fetch fresh briefing.
* For new high/extreme alerts: backend cannot push to anonymous devices without a token, so for MVP use Expo push tokens (store token + rounded place only) OR do background fetch. Pick Expo push tokens; document what is stored.

### Accessibility
* Screen reader labels on every control, status read as words
* Respect system font scaling, plus an in-app large text mode
* High contrast colors meeting WCAG AA, minimum 44x44 touch targets
* Plain language everywhere; Spanish fully translated (UI strings and templates)

---

## 12. Build plan (phases)

**Phase 1: Probes and fixtures (day 1 to 2)**
Probe scripts for NWS, AirNow, NOAA, beach water (county + state). Save fixtures. Write `docs/DATA_SOURCES.md` with what actually works.
*Done when:* every source has a working probe or a documented fallback.

**Phase 2: Backend core (day 3 to 5)**
Adapters, Hazard schema, rules engine + tests, briefing builder with templates only (no LLM yet), `/briefing`, `/hazards`, `/health`, scheduler, DEMO_MODE.
*Done when:* `/briefing` returns correct JSON for all 5 demo places, live and in demo mode, and rule tests pass.

**Phase 3: Mobile core (day 6 to 8)**
Expo app with Home, detail, places, settings, onboarding, offline cache, English + Spanish strings.
*Done when:* app runs in Expo Go on a phone and shows real briefings for saved places.

**Phase 4: AI (day 9 to 10)**
LLM briefing text with cache and template fallback; Ask SD endpoint and screen.
*Done when:* briefing reads naturally, high alerts use templates, chatbot refuses out of scope questions and cites sources.

**Phase 5: Notifications and polish (day 11 to 12)**
Morning notification, alert push, accessibility pass, loading and error states, app icon and name.

**Phase 6: Demo prep (day 13 to 14)**
Deploy backend (or run locally on laptop with phone on same network as backup), prepare DEMO_MODE "bad day" scenario, write `docs/DEMO_SCRIPT.md`, rehearse.

---

## 13. Privacy, safety, reliability (must haves)

**Privacy**
* Precise location stays on the device; server receives coordinates rounded to about 1 km
* No accounts, no names, no emails in MVP
* Profile activities stay on device and are sent per request, not stored server side
* Never send personal data to the LLM, only hazard data and place labels
* Privacy page in Settings lists every third party API used
* Owner is a minor: check age rules for app store accounts, push services, and any SMS provider with a parent or the internship before publishing

**Safety**
* Persistent disclaimer: "SafeSD does not replace official alerts. Follow AlertSanDiego and evacuation orders. In an emergency call 911."
* Official alerts always shown above anything derived
* No predictions presented as facts; any forecast is labeled as a forecast with its source
* High/extreme text from pre-reviewed templates only

**Reliability**
* "Last updated" time on everything, never show stale data as current
* Each source fails independently and degrades gracefully
* `/health` endpoint plus logs for every failed fetch
* Timeouts on every external call (5 sec), retries with backoff, cached fallback

---

## 14. Acceptance criteria (MVP is done when)
* [ ] Onboarding completes in under 60 seconds
* [ ] Briefing loads in under 2 seconds from cache, under 5 seconds fresh
* [ ] All 5 demo places return correct briefings from live data
* [ ] DEMO_MODE "bad day" scenario shows red status at Imperial Beach with clear advice, labeled as demo data
* [ ] Turning off Wi-Fi still shows the last briefing with an offline label
* [ ] Spanish mode translates all UI and briefing text
* [ ] Ask SD answers "Is it safe to swim at Imperial Beach today?" using real data and cites the source
* [ ] Every status uses icon + word + color
* [ ] Rules engine tests pass for every threshold and NWS event mapping
* [ ] No crash when any single source is down

---

## 15. Demo script outline (5 minutes)
1. **Problem (45 sec):** "To know if today is safe in San Diego you'd check NWS, AirNow, the County beach site, NOAA tides, CAL FIRE and SDG&E. Nobody does that."
2. **Solution (30 sec):** one app, one answer, personalized.
3. **Live demo (2.5 min):** scan QR in Expo Go. Onboard as Maria in Imperial Beach. Show red briefing (beach closed, heat). Switch to Rancho Bernardo (green). Toggle Spanish. Ask SD: "Can my kids swim at Imperial Beach today?" Show source and timestamp.
4. **How it works (45 sec):** official data in, deterministic rules decide severity, AI only explains and translates. Show the architecture diagram.
5. **Roadmap and impact (30 sec):** sewage forecasting, rip current detection, PSPS and evacuation, senior heat check-ins, SMS for people without smartphones, veteran community ambassadors trained through Prometheus.

---

## 16. Cost rules (target: $0 for MVP)

Claude Code must follow these when making technical choices:
* Only free data sources (NWS, NOAA, AirNow free key, data.ca.gov, County site).
* Expo Go for the demo. No App Store ($99/yr) or Play Store ($25 one time) until there is revenue.
* Expo Push for notifications. No Twilio/SMS in MVP.
* SQLite file database. No paid managed DB.
* Backend runs locally for the demo; optional deploy only on a free tier (Render / Fly.io). Add a `/health` warm up call before the demo since free tiers sleep.
* LLM cost control: templates first, LLM only for low/moderate lines and the chatbot; cache briefings per (rounded area, language, profile hash, data hash); cap tokens; cheapest capable model by default; provider swappable through env so a free tier provider can be used.
* No paid libraries or services without asking the owner.

## 17. Business model (for the pitch and future build)

Safety alerts are free for everyone, always.
* **Organization tier ($20 to $100/mo):** surf schools, beach hotels, schools (outdoor recess decisions), event planners, construction and landscaping crews. Dashboard, multiple sites, custom thresholds, staff alerts. Main revenue.
* **Premium ($2/mo):** family mode, unlimited places, custom alerts.
* **Local sponsor card:** one clearly labeled partner card, never on emergency screens.
* **Agency contracts:** dashboard plus anonymized, area level trend reports for City/County. Never sell personal data.
* **Grants:** NOAA, FEMA, California climate resilience funds, local competitions.

MVP does not build payments. Keep the code organized so an `org` tier can be added later (config driven features, places list without a hard limit).

## 18. Team and workflow

| Person | Owns | Key folders |
|---|---|---|
| Iyan Shivshankar (lead) | Backend data adapters, rules engine, API, pitch lead | `backend/app/adapters`, `backend/app/rules`, `backend/app/routers` |
| Shourya Pallachulla | Mobile app: screens, onboarding, offline cache, i18n, accessibility | `mobile/` |
| Alan Thomas | AI layer (briefing text, Ask SD), notifications, privacy/security, deploy | `backend/app/briefing`, `mobile/lib/notifications.ts`, deploy config |

* One GitHub repo, `main` protected, one branch per feature (`iyan/nws-adapter`, `shourya/home-screen`, `alan/llm-briefing`).
* Every PR reviewed by one teammate before merge.
* The API contract (Section 10 + Pydantic models in Section 7) is agreed first in Phase 1, so mobile can build against fixtures while the backend is in progress. Add a `backend/tests/fixtures/briefing_example.json` for Shourya to use immediately.
* 15 minute check in every other day.
* In the interview, each person presents their own part.

## 19. Roadmap (post MVP)
* Sewage contamination forecast for South Bay beaches (model on flow, tides, rain, wind, closure history)
* Rip current detection from beach webcams (only with permitted feeds)
* PSPS and evacuation alerts (via agency data partnerships)
* Senior heat check-ins by SMS with family escalation (Twilio)
* ShadeRoute shaded walking directions (tree canopy + building shadows)
* Community reports with verification
* Personal wildfire risk score and evacuation planner with offline routes
* More languages: Tagalog, Vietnamese, Arabic, Chinese
* Organization tier (surf schools, schools, event planners) and agency dashboard
