import { useEffect, useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { router } from "expo-router";
import { useTranslation } from "react-i18next";
import { getInsights } from "../lib/api";
import { useSettings } from "../lib/settings";
import { colors, font, shadow } from "../lib/theme";
import type { Insight, SavedPlace, Verdict } from "../lib/types";
import { Txt as Text } from "./Txt";
import { Appear } from "../lib/motion";

const ICON: Record<Verdict, string> = { go: "✓", care: "!", skip: "✕", na: "–" };
// the same status dots as the web page's plan tabs: symbol inside, colour around it
const DOT: Record<Verdict, { bg: string; fg: string }> = {
  go: { bg: colors.safe, fg: colors.white }, care: { bg: colors.care, fg: colors.ink },
  skip: { bg: colors.danger, fg: colors.white }, na: { bg: "#9aa1b2", fg: colors.white },
};

// what today means for each activity the person picked (all of them if they picked none).
// live only on purpose: an old "good to go" is worse than no answer, so nothing here is cached.
// version changes when the briefing refreshes, so both always show the same check
export function Plans({ place, version, fg }: { place: SavedPlace; version: string; fg: string }) {
  const { settings } = useSettings();
  const { t } = useTranslation();
  const [all, setAll] = useState<Insight[] | null>(null);
  const { language, demo, activities } = settings;

  useEffect(() => {
    let alive = true;
    setAll(null);
    getInsights(place, language, demo)
      .then((r) => alive && setAll(r.activities))
      .catch(() => {});
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [place.id, place.lat, place.lon, language, demo, version]);

  const shown = (all ?? []).filter((i) => activities.length === 0 || activities.includes(i.activity));
  if (shown.length === 0) return null;
  return (
    <View style={s.wrap}>
      <Text style={[s.h, { color: fg }]} accessibilityRole="header">{t("home.plansH")}</Text>
      <Pressable onPress={() => router.push("/settings")} accessibilityRole="link" hitSlop={8}>
        <Text style={[s.edit, { color: fg }]}>{t("home.plansEdit")}</Text>
      </Pressable>
      {shown.map((i, n) => (
        <Appear key={i.activity} index={n}>
        <View accessible style={s.row}>
          <View style={s.titleRow}>
            <View style={[s.dot, { backgroundColor: DOT[i.verdict].bg }]}>
              <Text style={[s.dotText, { color: DOT[i.verdict].fg }]} importantForAccessibility="no">{ICON[i.verdict]}</Text>
            </View>
            <Text style={[s.title, { color: fg }]}>{t(`acts.${i.activity}`)}: {i.say}</Text>
          </View>
          {i.points.map((p) => <Text key={p} style={[s.point, { color: fg }]}>{p}</Text>)}
          {i.best && i.verdict !== "skip" && <Text style={[s.point, s.best, { color: fg }]}>{i.best}</Text>}
        </View>
        </Appear>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { marginTop: 36 },
  h: { fontSize: 24, fontWeight: "600", marginBottom: 4, fontFamily: font.semibold },
  edit: { fontSize: 15, textDecorationLine: "underline", marginBottom: 14, opacity: 0.8 },
  row: { padding: 16, borderRadius: 20, backgroundColor: colors.white, borderWidth: 1, borderColor: colors.line, marginBottom: 10, gap: 4, ...shadow },
  titleRow: { flexDirection: "row", alignItems: "center", gap: 10, marginBottom: 2 },
  dot: { width: 24, height: 24, borderRadius: 12, alignItems: "center", justifyContent: "center" },
  dotText: { fontSize: 13, fontWeight: "700" },
  title: { flex: 1, fontSize: 18, lineHeight: 26, fontWeight: "600", fontFamily: font.semibold },
  point: { fontSize: 16, lineHeight: 23, fontFamily: font.regular },
  best: { fontWeight: "600", fontFamily: font.semibold },
});
