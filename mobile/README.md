# SafeSD phone app

Expo (React Native, TypeScript). Talks to https://safe-sd.vercel.app unless you point it somewhere else.

## run it on your phone

```
cd mobile
npm install
npx expo start
```

Install Expo Go, then scan the QR code. Phone and laptop need to be on the same wifi (or use `npx expo start --tunnel`).
Press `w` in the terminal to open it in a browser instead.

To use a backend running on your laptop:

```
EXPO_PUBLIC_API_URL=http://<laptop-ip>:8000 npx expo start
```

## install it as a real app

Needs a free Expo account. This builds an Android apk you can install from a link:

```
npx eas-cli@latest login
npx eas-cli@latest build --profile preview --platform android
```

iPhone builds outside Expo Go need a paid Apple developer account. The app id is `com.iyanskiz.safesd` in `app.json`. Change it before the first store upload if you want another one, it can't change after.

## how it works

* `app/` screens, `components/` pieces, `lib/` everything else, `locales/` english and spanish
* `lib/useBriefing.ts` shows the saved briefing first, then a fresh one. It checks again when the app is reopened after 5 minutes
* `lib/notifications.ts` one local notification a day at the chosen time. Scheduled on the phone, no push token. It's a reminder only. It does **not** warn about new alerts, that needs a server that stores push tokens and runs all the time
* `lib/sdZips.json` San Diego County ZIP centers, from the `zipcodes` npm package (BSD), so a ZIP never goes to a geocoder
* `components/Plans.tsx` go / care / skip per activity from `/insights`. Never cached, an old "good to go" is worse than none

`npm run typecheck` before you push.
