# SafeSD demo script (about 3 minutes)

## Before (the same day)
- Run `python backend/scripts/make_demo_fixtures.py`, commit and deploy.
- Open `/health` and click through all five places so nothing starts cold.
- Test the map on the presentation laptop and the app on each phone (`npx expo start --tunnel`).

## Run
1. Problem: San Diego warnings are spread across many sites.
2. Switch Data to **Demo scenario** and pick Imperial Beach. Say out loud that it is saved demo data.
3. Read the status and the first line. Point to the sources and the 911 disclaimer.
4. Toggle ES, then Large text.
5. Open "Your plans, checked" and pick Dog walks.
6. Ask: "Is it safe to swim today?" then "Why?"
7. Show the phone app on the same place.

## Honest answers
- Air quality is AirNow only if the key is set (`/health` shows it). Otherwise it is Open-Meteo model data.
- No instant push alerts yet. The app schedules a local morning reminder.
- Data refreshes when someone checks, not on a fixed 5 minute timer.
- Fixed rules set severity. AI only rewrites lower-severity lines and answers questions.
