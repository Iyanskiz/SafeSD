import React from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { Txt as Text } from "./Txt";
import { useTranslation } from "react-i18next";
import { colors, font, MIN_TOUCH, shadow } from "../lib/theme";
import type { BriefingItem } from "../lib/types";

// same look as the web page on phones: each line is a white card with a colored severity pill
const BADGE: Record<string, { bg: string; fg: string }> = {
  extreme: { bg: "#fde4e2", fg: colors.dangerInk },
  high: { bg: "#fde4e2", fg: colors.dangerInk },
  moderate: { bg: "#feefd4", fg: colors.careInk },
  low: { bg: "#e6e9ff", fg: colors.blueDeep },
};
const PLAIN = { bg: "#eef0f4", fg: colors.soft };

export function HazardRow({ item, onPress }: { item: BriefingItem; onPress: () => void }) {
  const { t } = useTranslation();
  const severity = t(`sev.${item.severity}`);
  const gap = item.advice_code === "DATA_GAP"; // our own "couldn't check" line, not a hazard with a level
  const type = gap ? t("types.gap") : t(`types.${item.type}`);
  const badge = gap ? PLAIN : BADGE[item.severity] ?? PLAIN;
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={t("home.a11yRow", { severity, type, text: item.text })}
      style={({ pressed }) => [s.card, { transform: [{ scale: pressed ? 0.98 : 1 }] }]}
    >
      <Text style={s.text}>{item.text}</Text>
      <View style={[s.badge, { backgroundColor: badge.bg }]}>
        <View style={[s.dot, { backgroundColor: badge.fg }]} />
        <Text style={[s.meta, { color: badge.fg }]}>
          {gap ? type : `${type} · ${severity}`}
          {item.text_source === "ai" ? ` · ${t("common.ai")}` : ""}
        </Text>
      </View>
    </Pressable>
  );
}

const s = StyleSheet.create({
  card: { minHeight: MIN_TOUCH, padding: 16, borderRadius: 20, marginBottom: 10, backgroundColor: colors.white, borderWidth: 1, borderColor: colors.line, ...shadow },
  text: { fontSize: 17, lineHeight: 24, color: colors.ink, fontFamily: font.regular },
  badge: { flexDirection: "row", alignItems: "center", gap: 6, alignSelf: "flex-start", marginTop: 10, paddingLeft: 8, paddingRight: 10, paddingVertical: 4, borderRadius: 999 },
  dot: { width: 6, height: 6, borderRadius: 3 },
  meta: { fontSize: 13, fontWeight: "600", fontFamily: font.semibold },
});
