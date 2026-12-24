// mirrors backend/app/models.py. that file is the source of truth, keep these in sync with it
export type Level = "green" | "yellow" | "red";
export type Severity = "info" | "low" | "moderate" | "high" | "extreme";
export type Activity = "beach" | "surf" | "dog" | "exercise" | "kids" | "sensitive";
export type Lang = "en" | "es";
export type HazardType =
  | "heat" | "flood" | "fire_weather" | "fire" | "earthquake" | "tsunami" | "surf" | "rip_current" | "beach_hazard"
  | "wind" | "air_quality" | "tide" | "water_quality" | "other";

// the watch list (GET /watch): things worth keeping an eye on, plus official links
export interface WatchCard {
  id: string; kind: string; level: Level | "info"; title: string; value: string; detail: string;
  source: string; source_url: string; fetched_at: string | null; is_stale: boolean;
}
export interface WatchLink { id: string; title: string; detail: string; url: string }
export interface WatchResponse { place_label: string; cards: WatchCard[]; links: WatchLink[]; missing_keys: string[]; generated_at: string; language: Lang }

export const ACTIVITIES: Activity[] = ["beach", "surf", "dog", "exercise", "kids", "sensitive"];

export interface BriefingItem {
  hazard_id: string;
  type: HazardType;
  severity: Severity;
  advice_code: string;
  text: string;
  text_source: "template" | "ai";
}
export interface SourceRef { name: string; url: string; fetched_at: string; is_stale: boolean }
export interface Briefing {
  place_label: string;
  overall: Level;
  headline: string;
  items: BriefingItem[];
  sources: SourceRef[];
  generated_at: string;
  language: Lang;
  any_stale: boolean;
  demo_mode: boolean;
  ai_written: boolean;
  disclaimer: string;
}
export interface Hazard {
  id: string;
  type: HazardType;
  severity: Severity;
  title: string;
  summary: string;
  area: string;
  starts_at: string | null;
  ends_at: string | null;
  value: number | null;
  unit: string | null;
  source: string;
  source_url: string;
  fetched_at: string;
  is_stale: boolean;
  is_official_alert: boolean;
  kind: string | null;
}
export interface HazardsResponse { hazards: Hazard[]; sources: SourceRef[] }

// a place the user saved. presets carry the backend place_id, custom places send lat/lon (rounded server side)
export interface SavedPlace { id: string; label: string; lat: number; lon: number; preset: boolean }
export interface ApiPlace { id: string; label: string; lat: number; lon: number; tide_station: string; coastal: boolean }

export type Verdict = "go" | "care" | "skip" | "na";
export interface Insight { activity: Activity; verdict: Verdict; say: string; points: string[]; best: string | null }
export interface Insights { place_label: string; coastal: boolean; activities: Insight[]; generated_at: string; language: Lang; demo_mode: boolean }

export interface AskTurn { role: "user" | "assistant"; text: string }
export interface AskAnswer {
  answer: string;
  alerts: string[]; // reviewed red level lines, shown above the answer
  sources: SourceRef[];
  topics: string[];
  answered_by: "ai" | "rules" | "emergency" | string;
  place_label: string;
  language: string;
  demo_mode: boolean;
  disclaimer: string;
}
