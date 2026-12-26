import type { Activity, ApiPlace, AskAnswer, AskTurn, Briefing, HazardsResponse, Insights, Lang, SavedPlace, WatchResponse } from "./types";

// the backend is live on vercel. override with EXPO_PUBLIC_API_URL (laptop ip, port 8000) for a local run
export const API_URL = (process.env.EXPO_PUBLIC_API_URL ?? "https://safe-sd.vercel.app").replace(/\/$/, "");
const TIMEOUT_MS = 10000;
const ASK_TIMEOUT_MS = 15000; // the backend gives the llm up to 8 sec

export class ApiError extends Error {}
// a message the server wrote on purpose (like the 20 questions an hour limit), safe to show as is
export class ApiMessage extends Error {}

async function request<T>(path: string, init: RequestInit, timeout: number): Promise<T> {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeout);
  try {
    const res = await fetch(`${API_URL}${path}`, { ...init, signal: ctl.signal });
    let body: unknown = null;
    try { body = await res.json(); } catch { /* an html error page or empty body */ }
    if (!res.ok) {
      const detail = (body as { detail?: unknown } | null)?.detail;
      throw typeof detail === "string" ? new ApiMessage(detail) : new ApiError(`HTTP ${res.status}`);
    }
    if (body === null) throw new ApiError("bad response");
    return body as T;
  } catch (e) {
    throw e instanceof ApiError || e instanceof ApiMessage ? e : new ApiError(e instanceof Error ? e.message : "network");
  } finally {
    clearTimeout(timer);
  }
}

// insights and the watch list are asked for right after the briefing. starting them together and sharing the
// answer for a short while means Today doesn't wait for three requests one after another
const shared = new Map<string, { at: number; p: Promise<unknown> }>();
const SHARE_MS = 30000;
function sharedGet<T>(path: string): Promise<T> {
  const hit = shared.get(path);
  if (hit && Date.now() - hit.at < SHARE_MS) return hit.p as Promise<T>;
  const p = request<T>(path, {}, TIMEOUT_MS);
  shared.set(path, { at: Date.now(), p });
  p.catch(() => shared.delete(path));
  return p;
}

function qs(params: Record<string, string | undefined>): string {
  const q = Object.entries(params)
    .filter(([, v]) => v !== undefined && v !== "")
    .map(([k, v]) => `${k}=${encodeURIComponent(v as string)}`)
    .join("&");
  return q ? `?${q}` : "";
}

// presets use place_id so the backend uses its tuned coordinates (the label override keeps renames);
// custom places send lat/lon + label
function where(p: SavedPlace): Record<string, string> {
  return p.preset ? { place_id: p.id, label: p.label } : { lat: String(p.lat), lon: String(p.lon), label: p.label };
}

export const getBriefing = (p: SavedPlace, lang: Lang, activities: Activity[], demo: boolean) =>
  request<Briefing>(`/briefing${qs({ ...where(p), lang, activities: activities.join(","), demo: demo ? "true" : undefined })}`, {}, TIMEOUT_MS);

export const getHazards = (p: SavedPlace, demo: boolean) =>
  request<HazardsResponse>(`/hazards${qs({ ...where(p), demo: demo ? "true" : undefined })}`, {}, TIMEOUT_MS);

export const getInsights = (p: SavedPlace, lang: Lang, demo: boolean) =>
  sharedGet<Insights>(`/insights${qs({ ...where(p), lang, demo: demo ? "true" : undefined })}`);

export const getWatch = (p: SavedPlace, lang: Lang, demo: boolean) =>
  sharedGet<WatchResponse>(`/watch${qs({ ...where(p), lang, demo: demo ? "true" : undefined })}`);

export const getPresets = () => request<ApiPlace[]>("/places/presets", {}, TIMEOUT_MS);

export const askSD = (p: SavedPlace, question: string, lang: Lang, demo: boolean, history: AskTurn[] = []) =>
  request<AskAnswer>(
    "/ask",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, lang, demo, history, ...(p.preset ? { place_id: p.id, label: p.label } : { lat: p.lat, lon: p.lon, label: p.label }) }),
    },
    ASK_TIMEOUT_MS,
  );
