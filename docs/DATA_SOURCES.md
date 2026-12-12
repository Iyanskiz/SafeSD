# Data sources

What actually works, checked with the probe scripts on Dec 11 2026. Rerun them anytime:

```
cd backend
.venv/Scripts/python scripts/probe_nws.py
.venv/Scripts/python scripts/probe_airnow.py
.venv/Scripts/python scripts/probe_noaa.py
.venv/Scripts/python scripts/probe_beach.py
```

Each one prints what it got and saves raw responses to `backend/tests/fixtures/`. Those fixtures are what DEMO_MODE and the tests run on.

| Source | Status | Key | Fixture |
|---|---|---|---|
| NWS alerts | works | no, just User-Agent | `nws_alerts_<place>.json`, `nws_alerts_ca_sample.json` |
| NWS hourly forecast | works | no | `nws_points_<place>.json`, `nws_hourly_<place>.json` |
| AirNow | not tested yet, need a key | yes (free) | `airnow_<place>.json` once we have one |
| Open-Meteo air quality | works, backup for AirNow | no | `openmeteo_aq_<place>.json` |
| NOAA tides | works | no | `noaa_tides_9410230.json`, `noaa_tides_9410170.json` |
| County beach water (DEH) | works, live, no official api | no | `county_beach_status.json`, `county_beach_sites.json` |
| State beach postings (data.ca.gov) | works but months old | no | `state_beach_postings_sd.json` |

## NWS

* `GET https://api.weather.gov/points/{lat},{lon}` then follow `properties.forecastHourly`. Points data basically never changes, so cache it per place.
* `GET https://api.weather.gov/alerts/active?point={lat},{lon}` for alerts. Each feature has `properties.event` (like "Wind Advisory"), `severity`, `headline`, `description`, `instruction`, `onset`, `ends`.
* User-Agent: `SafeSD/0.1 (github.com/Iyanskiz/SafeSD)`. NWS just wants some way to contact us, the repo link counts.
* Hourly gives ~156 periods (6.5 days). Fixtures only keep the first 48 so they stay small.
* **Imperial Beach coords from the handoff (32.5795, -117.1336) are in the ocean as far as NWS is concerned.** It returns marine zone PZZ740 and no county, so heat and other land alerts would get missed. Moved it to -117.1300, which gives CAZ043 / San Diego County and still says Imperial Beach.
* Same thing happens when coords get rounded to 2 decimals (Mission Beach 32.77, -117.25 is "ocean"). The NWS adapter checks for a county in the points response and nudges the point 0.01 east until it gets one. Mission Beach ends up at -117.24.
* Day I probed: Wind Advisory in Rancho Bernardo and Ramona (zone CAZ050), nothing at the coast. San Diego is usually quiet, so `nws_alerts_ca_sample.json` has 25 real CA alerts (High Surf Advisory, Beach Hazards Statement, Wind Advisory, High Wind Warning, Freeze Warning, etc.) to test the event mapping with.

## Air quality

* **AirNow** needs a free key from https://docs.airnowapi.org/. Put it in `backend/.env` as `AIRNOW_API_KEY` and the probe uses it automatically. Returns one row per pollutant, use the max `AQI`.
* **Open-Meteo** (`https://air-quality-api.open-meteo.com/v1/air-quality?latitude=..&longitude=..&current=us_aqi,...`) needs no key and already returns US AQI. It's modeled (CAMS forecast), not station readings, so label it like that. Day I probed: AQI 36 to 64 across the 5 places.
* Plan: AirNow first, Open-Meteo if AirNow fails or there's no key.

## NOAA tides

* `https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=predictions&datum=MLLW&station={id}&time_zone=lst_ldt&units=english&interval=hilo&format=json&begin_date=YYYYMMDD&end_date=YYYYMMDD&application=SafeSD`
* Returns `{"predictions": [{"t": "2026-12-11 09:20", "v": "5.635", "type": "H"}, ...]}`. `v` is a string.
* Stations: La Jolla `9410230`, San Diego Bay `9410170`. Both work.
* Asking for a full year sometimes 504s. Asking for a few days is fine, which is all the app needs.
* **King tide threshold.** Next 12 months of high tides:
  * La Jolla: top ~7.16 ft. 23 days at or above 6.5 ft, 6 days at or above 7.0 ft.
  * San Diego Bay: top ~7.56 ft. 58 days at or above 6.5 ft, 21 days at or above 7.0 ft.
  * The bay runs about 0.3 to 0.4 ft higher than La Jolla, so one 6.5 ft number flags the bay way more often.
  * **Decided:** per station, 7.0 ft for La Jolla and 7.3 ft for the bay (`app/rules/thresholds.py`). That flags 6 and 10 days in the next year, and both catch the Dec 23 to 25 king tides. `KING_TIDE_FT` in .env overrides both if needed.
* Low tides at or below -1.0 ft happen 36 times this year at La Jolla, which is good for the tide pooling info line.

## County beach water quality (the main one)

`https://cosdapps.sandiegocounty.gov/sdbeachinfo/` has no public api, but the page itself is an OutSystems app that loads everything from JSON endpoints. So we call those directly instead of scraping HTML.

How it works (see `probe_beach.py`):
1. `GET /sdbeachinfo/moduleservices/moduleinfo` gives `manifest.versionToken` (the module version).
2. `GET /sdbeachinfo/scripts/CoSD_Beach_Water_CW.MainFlow.HomeBlockNew.mvc.js` has an api version token for every endpoint. Regex them out every run so we don't hardcode them.
3. `POST /sdbeachinfo/screenservices/CoSD_Beach_Water_CW/MainFlow/HomeBlockNew/<Action>` with header `X-CSRFToken: T6C+9iB49TLra4jEsMeSckDMNhQ=` (the standard OutSystems anonymous token) and a body like
   `{"versionInfo": {"moduleVersion": ..., "apiVersion": ...}, "viewName": "MainFlow.Home", "screenData": {"variables": {}}, "inputParameters": {...}}`

Endpoints we use:
* `DataActionGetLastDateTime`: when the County last updated (`2026-12-11T18:09:23Z` when I probed).
* `ScreenDataSetGetClosures` / `ScreenDataSetGetAdvisoriesCount` / `ScreenDataSetGetWarnings`: counts.
* `ScreenDataSetGetRegionsNort` / `Central` / `South`: all 83 sampling sites with id, name, lat/lon.
* `ActionGetSitesByTypeNotification` with `{"EventTypeIdentifier": n}`: lat/lon of every site with that status. **1 = advisory, 2 = closure, 3 = warning.** I figured this out by matching against the counts (6 and 13), and the probe checks that they still match every run.
* Statuses only come back as coordinates, so join them to the site list on lat/lon rounded to 4 decimals. All 19 matched.

Day I probed: 13 closures (Imperial Beach Pier, the Tijuana River sites, Silver Strand, Coronado) and 6 advisories (La Jolla Cove, Children's Pool, Tecolote, Campland, Tidelands Park, Glorietta Bay). So the Imperial Beach "red" demo is real right now, not made up.

Risks:
* If the County republishes the app, the version tokens change. The probe pulls fresh ones every run, and if a call comes back with `hasApiVersionChanged` we fall back to the last good cache + state data, marked stale.
* Be polite: one full refresh is about 10 requests. Every 3 hours is plenty, they only update on weekdays.
* The home cache endpoint also returns their Google Maps key. We don't use it and never save it.

## State beach postings (fallback)

* CKAN dataset "beach-water-quality-postings-and-closures" on data.ca.gov.
* Postings resource `d5cd6a23-829c-426d-a63e-689a55a3db9c`, filter `{"CountyName": "San Diego"}`, sort `DateofAdvisory desc`.
* Bacteria results resource is `7bd961cf-abe4-433b-8033-378161237ff3` (2.3M rows).
* **Newest San Diego record is 2026-03-03**, so it's about 9 months behind. Only use it as a last resort and always show its age. The County source is what matters.
* **Decided:** the backend doesn't use it for live status at all. If the County is down we show the last good County data (marked stale) instead of 9 month old state postings.

## Tijuana River sewage

No API. Just link out from beach details for now (County DEH resources page, Surfrider, SD Coastkeeper).

## Not building in MVP

SDG&E PSPS, Genasys / AlertSanDiego evacuations, bluff collapse, webcams. No public feeds.
