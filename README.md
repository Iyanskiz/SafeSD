# SafeSD

An AI app that combines San Diego's beach, heat, fire, air quality and flood alerts into one personalized daily briefing, so people know what's safe and what to do today.

Built for the Prometheus AI internship interview.

**Team:** Iyan Shivshankar (backend, data, rules, pitch lead), Shourya Pallachulla (mobile app/website), Alan Thomas (AI layer, notifications, privacy, deploy)

## Start here
Read **[SafeSD.md](SafeSD.md)**, the full handoff doc: scope, data sources, architecture, rules engine, AI layer, screens, build phases, costs and demo script.


## Run it
* **Phone app:** see [mobile/README.md](mobile/README.md). `npm install`, `npx expo start`, scan the QR code in Expo Go.
* **Backend and web page:** see [backend/README.md](backend/README.md). Live at https://safe-sd.vercel.app

## Stack
Expo (React Native, TypeScript) app, Python FastAPI backend, SQLite, free public data (NWS, NOAA, AirNow, County and state beach data).
