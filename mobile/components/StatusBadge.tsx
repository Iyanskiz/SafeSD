import React from "react";
import { StyleSheet, View } from "react-native";
import { Txt as Text } from "./Txt";
import { useTranslation } from "react-i18next";
import { colors, font, levelIcon, levelTheme, radius, shadow } from "../lib/theme";
import type { Level } from "../lib/types";
import { PulseRing } from "../lib/motion";

// icon + word + color, never color alone: a white pill with the symbol inside a status dot, like the web page
export function StatusBadge({ level }: { level: Level }) {
  const { t } = useTranslation();
  const { accent } = levelTheme[level];
  return (
    <View style={s.badge} accessible accessibilityLabel={t(`levelWord.${level}`)}>
      <View style={s.dotWrap}>
        <PulseRing color={accent} size={28} active={level !== "green"} />
        <View style={[s.dot, { backgroundColor: accent }]}>
          <Text style={[s.icon, { color: level === "yellow" ? colors.ink : colors.white }]} importantForAccessibility="no">{levelIcon[level]}</Text>
        </View>
      </View>
      <Text style={s.word}>{t(`levelWord.${level}`)}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  badge: { flexDirection: "row", alignItems: "center", gap: 10, alignSelf: "flex-start", minHeight: 44, paddingLeft: 8, paddingRight: 18, borderRadius: radius, backgroundColor: colors.white, ...shadow },
  dotWrap: { width: 28, height: 28, alignItems: "center", justifyContent: "center" },
  dot: { width: 28, height: 28, borderRadius: 14, alignItems: "center", justifyContent: "center" },
  icon: { fontSize: 14, fontWeight: "700", fontFamily: font.semibold },
  word: { fontSize: 17, fontWeight: "600", color: colors.ink, fontFamily: font.semibold },
});
