import AsyncStorage from "@react-native-async-storage/async-storage";
import { getLocales } from "expo-localization";
import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import i18n from "./i18n";
import type { Activity, Lang, SavedPlace } from "./types";

// everything here stays on the device. activities are sent per request and never stored server side
export interface Settings {
  onboarded: boolean;
  language: Lang;
  activities: Activity[];
  places: SavedPlace[];
  activePlaceId: string | null;
  briefingTime: string; // "07:00". the schedule itself lives in lib/notifications.ts
  notify: boolean; // daily briefing notification, on only after the phone gave permission
  demo: boolean;
  largeText: boolean; // in-app large text mode, on top of system font scaling
}

// same five demo places the backend serves at /places/presets. the app uses them offline-first,
// the real list is fetched on Home so coordinates stay whatever the backend says
export const PRESET_PLACES: SavedPlace[] = [
  { id: "imperial_beach", label: "Imperial Beach", lat: 32.58, lon: -117.13, preset: true },
  { id: "la_jolla_shores", label: "La Jolla Shores", lat: 32.86, lon: -117.25, preset: true },
  { id: "mission_beach", label: "Mission Beach", lat: 32.77, lon: -117.25, preset: true },
  { id: "rancho_bernardo", label: "Rancho Bernardo", lat: 33.02, lon: -117.08, preset: true },
  { id: "ramona", label: "Ramona", lat: 33.04, lon: -116.87, preset: true },
];

const KEY = "safesd:settings";
const deviceLang = (): Lang => (getLocales()[0]?.languageCode === "es" ? "es" : "en");

const defaults = (): Settings => ({
  onboarded: false, language: deviceLang(), activities: [], places: [], activePlaceId: null, briefingTime: "07:00", notify: false, demo: false, largeText: false,
});

interface Ctx {
  ready: boolean;
  settings: Settings;
  update: (patch: Partial<Settings>) => void;
  activePlace: SavedPlace | null;
  // the saved places, for the place switcher on Home and Ask SD
  chips: SavedPlace[];
}
const SettingsContext = createContext<Ctx | null>(null);

export function SettingsProvider({ children }: { children: React.ReactNode }) {
  const [settings, setSettings] = useState<Settings>(defaults);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    AsyncStorage.getItem(KEY)
      .then((raw) => {
        if (raw) setSettings({ ...defaults(), ...JSON.parse(raw) });
      })
      .catch(() => {})
      .finally(() => setReady(true));
  }, []);

  useEffect(() => {
    i18n.changeLanguage(settings.language);
  }, [settings.language]);

  const update = useCallback((patch: Partial<Settings>) => {
    setSettings((prev) => {
      const next = { ...prev, ...patch };
      AsyncStorage.setItem(KEY, JSON.stringify(next)).catch(() => {});
      return next;
    });
  }, []);

  const value = useMemo<Ctx>(() => {
    const chips = settings.places;
    const activePlace = chips.find((p) => p.id === settings.activePlaceId) ?? chips[0] ?? null;
    return { ready, settings, update, activePlace, chips };
  }, [ready, settings, update]);

  return <SettingsContext.Provider value={value}>{children}</SettingsContext.Provider>;
}

export function useSettings(): Ctx {
  const ctx = useContext(SettingsContext);
  if (!ctx) throw new Error("useSettings must be used inside SettingsProvider");
  return ctx;
}
