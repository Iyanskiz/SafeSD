import React from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { Txt as Text } from "./Txt";
import { useTranslation } from "react-i18next";
import { font, MIN_TOUCH } from "../lib/theme";
import type { BriefingItem } from "../lib/types";

export function HazardRow({ item, fg, onPress }: { item: BriefingItem; fg: string; onPress: () => void }) {
  const { t } = useTranslation();
  const severity = t(`sev.${item.severity}`);
  const gap = item.advice_code === "DATA_GAP"; // our own "couldn't check" line, not a hazard with a level
  const type = gap ? t("types.gap") : t(`types.${item.type}`);
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={t("home.a11yRow", { severity, type, text: item.text })}
      style={({ pressed }) => [s.row, { borderTopColor: `${fg}33`, opacity: pressed ? 0.7 : 1 }]}
    >
      <Text style={[s.text, { color: fg }]}>{item.text}</Text>
      <Text style={[s.meta, { color: fg }]}>
        {gap ? type : `${type} · ${severity}`}
        {item.text_source === "ai" ? ` · ${t("common.ai")}` : ""}
      </Text>
    </Pressable>
  );
}

const s = StyleSheet.create({
  row: { minHeight: MIN_TOUCH, paddingVertical: 14, borderTopWidth: 1 },
  text: { fontSize: 18, lineHeight: 26, fontFamily: font.regular },
  meta: { fontSize: 15, fontWeight: "600", marginTop: 4, fontFamily: font.semibold },
});
