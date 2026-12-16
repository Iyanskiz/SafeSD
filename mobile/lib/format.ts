import type { Lang } from "./types";

export const formatTime = (iso: string, lang: Lang) =>
  new Date(iso).toLocaleTimeString(lang === "es" ? "es-US" : "en-US", { hour: "numeric", minute: "2-digit" });

export const formatDateTime = (iso: string, lang: Lang) =>
  new Date(iso).toLocaleString(lang === "es" ? "es-US" : "en-US", { weekday: "short", hour: "numeric", minute: "2-digit" });
