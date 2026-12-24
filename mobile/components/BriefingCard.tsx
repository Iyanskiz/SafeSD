import React from "react";
import { StyleSheet, View } from "react-native";
import { Txt as Text } from "./Txt";
import { useTranslation } from "react-i18next";
import { font, levelTheme } from "../lib/theme";
import type { Briefing } from "../lib/types";
import { HazardRow } from "./HazardRow";
import { StatusBadge } from "./StatusBadge";

// the big answer: status word, one sentence, up to 5 rows. the colors come from the status, like the web page's "today" section
export function BriefingCard({ briefing, onOpenItem }: { briefing: Briefing; onOpenItem: (hazardId: string) => void }) {
  const { t } = useTranslation();
  const { fg } = levelTheme[briefing.overall];
  return (
    <View
      accessible={false}
      accessibilityLabel={t("home.a11yStatus", { place: briefing.place_label, word: t(`levelWord.${briefing.overall}`), headline: briefing.headline })}
    >
      <StatusBadge level={briefing.overall} />
      <Text style={[s.level, { color: fg }]} accessibilityRole="header" numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.6}>{t(`levels.${briefing.overall}`)}</Text>
      <Text style={[s.headline, { color: fg }]}>{briefing.headline}</Text>
      <View style={s.items}>
        {briefing.items.length === 0 ? (
          <Text style={[s.empty, { color: fg }]}>{t("home.noItems", { place: briefing.place_label })}</Text>
        ) : (
          briefing.items.map((item) => (
            <HazardRow key={item.hazard_id} item={item} onWhite={briefing.overall === "green"} onPress={() => onOpenItem(item.hazard_id)} />
          ))
        )}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  level: { fontSize: 56, lineHeight: 58, fontWeight: "600", letterSpacing: -2, marginTop: 20, fontFamily: font.semibold },
  headline: { fontSize: 22, lineHeight: 28, fontWeight: "600", marginTop: 16, fontFamily: font.semibold },
  items: { marginTop: 24 },
  empty: { fontSize: 18, lineHeight: 26, fontFamily: font.regular },
});
