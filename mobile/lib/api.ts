import type { Activity, Briefing, HazardsResponse, Lang, SavedPlace, ApiPlace } from "./types";

// the backend is live on vercel. override with EXPO_PUBLIC_API_URL (laptop ip, port 8000) for a local run
export const API_URL = (process.env.EXPO_PUBLIC_API_URL ?? "https://safe-sd.vercel.app").replace(/\/$/, "");
const TIMEOUT_MS = 10000;

export class ApiError extends Error {}

async function get<T>(path: string, params: Record<string, string | undefined>): Promise<T> {
  const q = Object.entries(params)
    .filter(([, v]) => v !== undefined && v !== "")
    .map(([k, v]) => `${k}=${encodeURIComponent(v as string)}`)
    .join("&");
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), TIMEOUT_MS);
  try {
    const res = await fetch(`${API_URL}${path}${q ? `?${q}` : ""}`, { signal: ctl.signal });
    if (!res.ok) throw new ApiError(`HTTP ${res.status}`);
    return (await res.json()) as T;
  } catch (e) {
    throw e instanceof ApiError ? e : new ApiError(e instanceof Error ? e.message : "network");
  } finally {
    clearTimeout(timer);
  }
}

// presets use place_id so the backend uses its tuned coordinates; custom places send lat/lon + label
function where(p: SavedPlace): Record<string, string> {
  return p.preset ? { place_id: p.id } : { lat: String(p.lat), lon: String(p.lon), label: p.label };
}

export const getBriefing = (p: SavedPlace, lang: Lang, activities: Activity[], demo: boolean) =>
  get<Briefing>("/briefing", { ...where(p), lang, activities: activities.join(","), demo: demo ? "true" : undefined });

export const getHazards = (p: SavedPlace, demo: boolean) =>
  get<HazardsResponse>("/hazards", { ...where(p), demo: demo ? "true" : undefined });

export const getPresets = () => get<ApiPlace[]>("/places/presets", {});
