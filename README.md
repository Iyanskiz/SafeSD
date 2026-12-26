# SafeSD

An AI app that combines San Diego's beach, heat, fire, air quality and flood alerts into one personalized daily briefing, so people know what's safe and what to do today.

Built for the Prometheus AI internship interview.

**Team:** Iyan Shivshankar (backend, data, rules, pitch lead), Shourya Pallachulla (mobile app/website), Alan Thomas (AI layer, notifications, privacy, deploy)

## What's in it
* **Today:** one answer for your place (safe, take care, or skip it), the two things that matter most first, the rest a tap away.
* **What we're watching:** wildfires (NIFC), earthquakes (USGS), surf (NOAA buoys), UV, border waits (CBP), open shelters (FEMA), drought and tsunami. Only amber or red items get a card.
* **Your plans:** a verdict and best hour for the beach, surfing, dog walks, running, kids and health sensitive people.
* **Ask SD:** questions about today in English or Spanish. Fixed rules set every level; AI only words the answer, and the app answers from the rules when no key is set.
* **Phone app:** the same briefing in Expo, with onboarding, places, Ask SD and large text.

## Keys (all optional, set in Vercel's environment variables)
* `GROQ_API_KEY`: AI wording for briefings and Ask SD (free tier). `GEMINI_API_KEY` or `ANTHROPIC_API_KEY` work too.
* `AIRNOW_API_KEY`: official air quality readings instead of the model estimate.
* `PURPLEAIR_API_KEY`: the smoke card on the watch list.

## Start here
Read **[SafeSD.md](SafeSD.md)**, the full handoff doc: scope, data sources, architecture, rules engine, AI layer, screens, build phases, costs and demo script.


## Run it
* **Phone app:** see [mobile/README.md](mobile/README.md). `npm install`, `npx expo start`, scan the QR code in Expo Go.
* **Backend and web page:** see [backend/README.md](backend/README.md). Live at https://safe-sd.vercel.app

## Stack
Expo (React Native, TypeScript) app, Python FastAPI backend on Vercel, SQLite cache, free public data (NWS, NOAA, AirNow, County beach data, NIFC, USGS, CBP, FEMA, US Drought Monitor). Tests run on every push (`.github/workflows/tests.yml`).
