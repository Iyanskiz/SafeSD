import type { Lang } from "./types";

export const formatTime = (iso: string, lang: Lang) =>
  new Date(iso).toLocaleTimeString(lang === "es" ? "es-US" : "en-US", { hour: "numeric", minute: "2-digit" });

// just the time for today, day and date for anything older, so an old briefing can't pass for this morning's
export const formatWhen = (iso: string, lang: Lang) => {
  const d = new Date(iso);
  if (d.toDateString() === new Date().toDateString()) return formatTime(iso, lang);
  return d.toLocaleString(lang === "es" ? "es-US" : "en-US", { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
};

export const formatDateTime = (iso: string, lang: Lang) =>
  new Date(iso).toLocaleString(lang === "es" ? "es-US" : "en-US", { weekday: "short", hour: "numeric", minute: "2-digit" });
