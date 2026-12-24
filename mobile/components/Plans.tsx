import React, { useEffect, useState } from "react";
import { StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";
import { getInsights } from "../lib/api";
import { useSettings } from "../lib/settings";
import { font } from "../lib/theme";
import type { Insight, SavedPlace, Verdict } from "../lib/types";
import { Txt as Text } from "./Txt";

const ICON: Record<Verdict, string> = { go: "✓", care: "!", skip: "✕", na: "–" };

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
      {shown.map((i) => (
        <View key={i.activity} accessible style={s.row}>
          <Text style={[s.title, { color: fg }]}>
            {ICON[i.verdict]}  {t(`acts.${i.activity}`)}: {i.say}
          </Text>
          {i.points.map((p) => <Text key={p} style={[s.point, { color: fg }]}>{p}</Text>)}
          {i.best && i.verdict !== "skip" && <Text style={[s.point, s.best, { color: fg }]}>{i.best}</Text>}
        </View>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { marginTop: 36 },
  h: { fontSize: 24, fontWeight: "600", marginBottom: 10, fontFamily: font.semibold },
  row: { padding: 16, borderRadius: 20, backgroundColor: "#f4f4f5", marginBottom: 10, gap: 4 },
  title: { fontSize: 18, lineHeight: 26, fontWeight: "600", fontFamily: font.semibold },
  point: { fontSize: 16, lineHeight: 23, fontFamily: font.regular },
  best: { fontWeight: "600", fontFamily: font.semibold },
});
