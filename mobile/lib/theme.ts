// colors, shape and tone copied from the web preview (backend/app/static/index.html) so the app and page match
import type { Level } from "./types";

export const colors = {
  white: "#ffffff",
  ink: "#0a0a0a",
  soft: "#3d3d3d",
  blue: "#2436ff",
  red: "#ff3b1f",
  yellow: "#ffd400",
  navy: "#050a5c",
  field: "#f0f0f0",
};

// the whole screen takes today's status, like the "today" section on the web page
export const levelTheme: Record<Level, { bg: string; fg: string }> = {
  green: { bg: colors.white, fg: colors.blue },
  yellow: { bg: colors.yellow, fg: colors.ink },
  red: { bg: colors.red, fg: colors.ink },
};

// status is never color alone: icon + word + color (handoff section 11)
export const levelIcon: Record<Level, string> = { green: "✓", yellow: "!", red: "▲" };

// the web page uses Roundo (fontshare). it is not bundled yet, so this falls back to the system font.
// to switch: add the .ttf files to assets/fonts, load them in app/_layout.tsx, and set the names here.
export const font = { regular: undefined as string | undefined, semibold: undefined as string | undefined };

export const radius = 999;
export const MIN_TOUCH = 44;
