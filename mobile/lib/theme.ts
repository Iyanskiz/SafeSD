// colors, shape and tone copied from the web preview (backend/app/static/index.html) so the app and page match
import type { Level } from "./types";

// one cool family (navy + ocean blue), one warm accent (sand); green / amber / red only for status
export const colors = {
  white: "#ffffff",
  ink: "#0b1630",
  soft: "#4a546e",
  muted: "#6b7489",
  blue: "#3550ff",
  blueDeep: "#1d2fb8",
  red: "#ef4438",
  yellow: "#ffc04d",
  navy: "#0e1b3d",
  field: "#eef1f6",
  bg: "#f5f7fb",
  line: "#0b163017",
  safe: "#18b47b",
  care: "#f5a524",
  danger: "#ef4438",
  safeInk: "#0b7a52",
  careInk: "#8f5300",
  dangerInk: "#c2281d",
};

// today's card takes a soft tint of the status, like the "today" section on the web page.
// accent is the status dot, deep is the big status word
export const levelTheme: Record<Level, { bg: string; fg: string; accent: string; deep: string }> = {
  green: { bg: "#e3f3ef", fg: colors.ink, accent: colors.safe, deep: colors.safeInk },
  yellow: { bg: "#fbefdc", fg: colors.ink, accent: colors.care, deep: colors.careInk },
  red: { bg: "#fbe8e8", fg: colors.ink, accent: colors.danger, deep: colors.dangerInk },
};

// soft card shadow used by the briefing lines and plans
export const shadow = { shadowColor: "#0b1630", shadowOpacity: 0.08, shadowRadius: 14, shadowOffset: { width: 0, height: 6 }, elevation: 2 };

// status is never color alone: icon + word + color (handoff section 11)
export const levelIcon: Record<Level, string> = { green: "✓", yellow: "!", red: "▲" };

// the web page uses Roundo (fontshare). it is not bundled yet, so this falls back to the system font.
// to switch: add the .ttf files to assets/fonts, load them in app/_layout.tsx, and set the names here.
export const font = { regular: undefined as string | undefined, semibold: undefined as string | undefined };

export const radius = 999;
export const MIN_TOUCH = 44;
