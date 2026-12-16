import React from "react";
import { StyleSheet, View } from "react-native";
import { Txt as Text } from "./Txt";
import { useTranslation } from "react-i18next";
import { font, levelIcon, levelTheme, radius } from "../lib/theme";
import type { Level } from "../lib/types";

// icon + word + color, never color alone. on the field the badge inverts so it stands out
export function StatusBadge({ level }: { level: Level }) {
  const { t } = useTranslation();
  const { bg, fg } = levelTheme[level];
  return (
    <View style={[s.badge, { backgroundColor: fg }]} accessible accessibilityLabel={t(`levelWord.${level}`)}>
      <Text style={[s.icon, { color: bg }]} importantForAccessibility="no">{levelIcon[level]}</Text>
      <Text style={[s.word, { color: bg }]}>{t(`levelWord.${level}`)}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  badge: { flexDirection: "row", alignItems: "center", gap: 8, alignSelf: "flex-start", minHeight: 44, paddingHorizontal: 18, borderRadius: radius },
  icon: { fontSize: 20, fontWeight: "700", fontFamily: font.semibold },
  word: { fontSize: 17, fontWeight: "600", fontFamily: font.semibold },
});
