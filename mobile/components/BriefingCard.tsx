import React, { useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { Txt as Text } from "./Txt";
import { useTranslation } from "react-i18next";
import { font, levelTheme } from "../lib/theme";
import type { Briefing } from "../lib/types";
import { HazardRow } from "./HazardRow";
import { StatusBadge } from "./StatusBadge";
import { Appear, SpringIn } from "../lib/motion";

// the big answer: status word, one sentence, up to 5 rows. the colors come from the status, like the web page's "today" section
export function BriefingCard({ briefing, onOpenItem }: { briefing: Briefing; onOpenItem: (hazardId: string) => void }) {
  const { t } = useTranslation();
  const { fg, deep } = levelTheme[briefing.overall];
  // the two that matter most up front, the rest one tap away
  const [all, setAll] = useState(false);
  const SHOW = 2;
  const shown = all ? briefing.items : briefing.items.slice(0, SHOW);
  const extra = briefing.items.length - SHOW;
  return (
    <View
      accessible={false}
      accessibilityLabel={t("home.a11yStatus", { place: briefing.place_label, word: t(`levelWord.${briefing.overall}`), headline: briefing.headline })}
    >
      <StatusBadge level={briefing.overall} />
      <SpringIn key={briefing.overall}>
        <Text style={[s.level, { color: deep }]} accessibilityRole="header" numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.6}>{t(`levels.${briefing.overall}`)}</Text>
      </SpringIn>
      <Text style={[s.headline, { color: fg }]}>{briefing.headline}</Text>
      <View style={s.items}>
        {briefing.items.length === 0 ? (
          <Text style={[s.empty, { color: fg }]}>{t("home.noItems", { place: briefing.place_label })}</Text>
        ) : (
          shown.map((item, i) => (
            <Appear key={item.hazard_id} index={i}>
              <HazardRow item={item} onPress={() => onOpenItem(item.hazard_id)} />
            </Appear>
          ))
        )}
        {extra > 0 && (
          <Pressable accessibilityRole="button" accessibilityState={{ expanded: all }} onPress={() => setAll(!all)} hitSlop={8}>
            <Text style={[s.more, { color: fg }]}>{all ? t("home.lessItems") : t("home.moreItems", { count: extra })}</Text>
          </Pressable>
        )}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  level: { fontSize: 52, lineHeight: 56, fontWeight: "600", letterSpacing: -2, marginTop: 20, fontFamily: font.semibold },
  headline: { fontSize: 20, lineHeight: 26, fontWeight: "600", marginTop: 16, fontFamily: font.semibold },
  items: { marginTop: 24 },
  empty: { fontSize: 18, lineHeight: 26, fontFamily: font.regular },
  more: { fontSize: 15, fontWeight: "600", textDecorationLine: "underline", paddingVertical: 8, fontFamily: font.semibold },
});
