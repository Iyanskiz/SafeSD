import React from "react";
import { Linking, Pressable, StyleSheet, View } from "react-native";
import { Txt as Text } from "./Txt";
import { useTranslation } from "react-i18next";
import { font } from "../lib/theme";
import type { Briefing, Lang } from "../lib/types";
import { formatTime } from "../lib/format";

export function SourceFooter({ briefing, fg, lang, offlineSince }: { briefing: Briefing; fg: string; lang: Lang; offlineSince: string | null }) {
  const { t } = useTranslation();
  return (
    <View style={s.wrap}>
      <Text style={[s.line, { color: fg }]} accessibilityLiveRegion="polite">
        {offlineSince
          ? t("home.offline", { time: formatTime(offlineSince, lang) })
          : t("home.updated", { time: formatTime(briefing.generated_at, lang) })}
        {briefing.any_stale ? ` · ${t("common.stale")}` : ""}
      </Text>
      <Text style={[s.line, { color: fg }]}>
        {t("home.sources")}:{" "}
        {briefing.sources.map((src, i) => (
          <Text key={src.name} accessibilityRole="link" style={s.link} onPress={() => Linking.openURL(src.url)}>
            {src.name}
            {src.is_stale ? ` (${t("common.stale")})` : ""}
            {i < briefing.sources.length - 1 ? ", " : ""}
          </Text>
        ))}
      </Text>
      {/* persistent disclaimer, from the backend so the wording stays in one place */}
      <Text style={[s.line, { color: fg }]}>{briefing.disclaimer}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { gap: 8, marginTop: 28 },
  line: { fontSize: 15, lineHeight: 24, fontFamily: font.regular },
  link: { fontWeight: "600", textDecorationLine: "underline", fontFamily: font.semibold },
});
