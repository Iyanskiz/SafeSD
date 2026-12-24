import React from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { Txt as Text } from "./Txt";
import { useTranslation } from "react-i18next";
import { colors, font, MIN_TOUCH } from "../lib/theme";
import type { BriefingItem } from "../lib/types";

// same look as the web page on phones: each line is a white card with a colored severity pill
const BADGE: Record<string, { bg: string; fg: string }> = {
  extreme: { bg: colors.red, fg: colors.white },
  high: { bg: colors.red, fg: colors.white },
  moderate: { bg: colors.yellow, fg: colors.ink },
  low: { bg: "#dfe3ff", fg: colors.blue },
};
const PLAIN = { bg: "#ececec", fg: colors.ink };

export function HazardRow({ item, onWhite, onPress }: { item: BriefingItem; onWhite?: boolean; onPress: () => void }) {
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
      style={({ pressed }) => [s.card, { backgroundColor: onWhite ? "#f0f2ff" : colors.white, transform: [{ scale: pressed ? 0.98 : 1 }] }]}
    >
      <Text style={s.text}>{item.text}</Text>
      <View style={[s.badge, { backgroundColor: badge.bg }]}>
        <Text style={[s.meta, { color: badge.fg }]}>
          {gap ? type : `${type} · ${severity}`}
          {item.text_source === "ai" ? ` · ${t("common.ai")}` : ""}
        </Text>
      </View>
    </Pressable>
  );
}

const s = StyleSheet.create({
  card: { minHeight: MIN_TOUCH, padding: 16, borderRadius: 20, marginBottom: 10 },
  text: { fontSize: 17, lineHeight: 24, color: colors.ink, fontFamily: font.regular },
  badge: { alignSelf: "flex-start", marginTop: 10, paddingHorizontal: 10, paddingVertical: 4, borderRadius: 999 },
  meta: { fontSize: 13, fontWeight: "600", fontFamily: font.semibold },
});
