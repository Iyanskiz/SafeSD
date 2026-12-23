import { useCallback, useEffect, useRef, useState } from "react";
import { AppState } from "react-native";
import { getBriefing } from "./api";
import { loadCache, saveCache } from "./cache";
import type { Activity, Briefing, Lang, SavedPlace } from "./types";

const RECHECK_MS = 5 * 60 * 1000;

export interface BriefingState {
  briefing: Briefing | null;
  loading: boolean;
  refreshing: boolean;
  // set when the live call failed and we are showing the last saved briefing (or nothing)
  offlineSince: string | null;
  failed: boolean;
  refresh: () => void;
}

// cache first so Home paints instantly, then try fresh. if fresh fails, keep the cached one and say so
export function useBriefing(place: SavedPlace | null, lang: Lang, activities: Activity[], demo: boolean): BriefingState {
  const [briefing, setBriefing] = useState<Briefing | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [offlineSince, setOfflineSince] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const seq = useRef(0);
  const lastTry = useRef(0);

  const acts = [...activities].sort().join(",");
  const key = place ? `briefing:${place.id}:${place.preset ? "" : `${place.lat},${place.lon}:`}${lang}:${acts}:${demo}` : "";

  const run = useCallback(
    async (pull: boolean) => {
      if (!place) return;
      const mine = ++seq.current;
      lastTry.current = Date.now();
      pull ? setRefreshing(true) : setLoading(true);
      let cachedAt: string | null = null;
      if (!pull) {
        const cached = await loadCache<Briefing>(key);
        if (mine !== seq.current) return;
        setBriefing(cached ? cached.data : null);
        cachedAt = cached ? cached.savedAt : null;
        if (cached) setLoading(false);
      }
      try {
        const fresh = await getBriefing(place, lang, activities, demo);
        if (mine !== seq.current) return;
        setBriefing(fresh);
        setOfflineSince(null);
        setFailed(false);
        saveCache(key, fresh);
      } catch {
        if (mine !== seq.current) return;
        const cached = cachedAt ? cachedAt : (await loadCache<Briefing>(key))?.savedAt ?? null;
        if (mine !== seq.current) return;
        setOfflineSince(cached);
        setFailed(cached === null);
        if (cached === null) setBriefing(null);
      } finally {
        if (mine === seq.current) {
          setLoading(false);
          setRefreshing(false);
        }
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [key],
  );

  useEffect(() => {
    run(false);
  }, [run]);

  // phones keep apps in memory for days. opening it in the morning has to check again, not show last night's status
  useEffect(() => {
    const sub = AppState.addEventListener("change", (state) => {
      if (state === "active" && Date.now() - lastTry.current > RECHECK_MS) run(true);
    });
    return () => sub.remove();
  }, [run]);

  return { briefing, loading, refreshing, offlineSince, failed, refresh: () => run(true) };
}
