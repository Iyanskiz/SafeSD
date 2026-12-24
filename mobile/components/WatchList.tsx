import React, { useEffect, useState } from "react";
import { Linking, Pressable, StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";
import { getWatch } from "../lib/api";
import { formatWhen } from "../lib/format";
import { Appear, PulseRing, tap } from "../lib/motion";
import { useSettings } from "../lib/settings";
import { colors, font, shadow } from "../lib/theme";
import type { SavedPlace, WatchResponse } from "../lib/types";
import { Txt as Text } from "./Txt";

const DOT = { green: colors.safe, yellow: colors.care, red: colors.danger, info: colors.blue };

// fires, quakes, surf, uv, shelters, border waits, drought and tsunami for this place, plus official links.
// refetched with the briefing (version changes when it refreshes)
export function WatchList({ place, version }: { place: SavedPlace; version: string }) {
  const { settings } = useSettings();
  const { t } = useTranslation();
  const [data, setData] = useState<WatchResponse | null>(null);
  const [failed, setFailed] = useState(false);
  const [showCalm, setShowCalm] = useState(false);
  const [showLinks, setShowLinks] = useState(false);
  const { language, demo } = settings;

  useEffect(() => {
    let alive = true;
    setFailed(false);
    getWatch(place, language, demo)
      .then((r) => alive && setData(r))
      .catch(() => alive && setFailed(true));
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [place.id, place.lat, place.lon, language, demo, version]);

  if (!data) return failed ? <Text style={s.err}>{t("home.watchErr")}</Text> : null;
  // only what needs attention shows as a card. the rest folds into one calm line
  const loud = data.cards.filter((c) => c.level === "red" || c.level === "yellow");
  const calm = data.cards.filter((c) => !loud.includes(c));
  const visible = loud;
  return (
    <View style={s.wrap}>
      <Text style={s.h} accessibilityRole="header">{t("home.watchH")}</Text>
      {visible.map((c, i) => (
        <Appear key={c.id} index={i}>
          <View
            accessible
            style={[s.card, c.level === "red" && s.cardRed, c.level === "yellow" && s.cardYellow]}
          >
            <View style={s.top}>
              <View style={s.dotWrap}>
                <PulseRing color={DOT[c.level]} size={10} active={c.level === "red" || c.level === "yellow"} />
                <View style={[s.dot, { backgroundColor: DOT[c.level] }]} />
              </View>
              <Text style={s.title}>{c.title}</Text>
            </View>
            <Text style={s.value}>{c.value}</Text>
            <Text style={s.detail}>{c.detail}</Text>
            <Text accessibilityRole="link" style={s.src} onPress={() => Linking.openURL(c.source_url)}>
              {c.source}{c.fetched_at ? ` · ${formatWhen(c.fetched_at, language)}` : ""}{c.is_stale ? ` · ${t("common.stale")}` : ""}
            </Text>
          </View>
        </Appear>
      ))}
      {calm.length > 0 && (
        <View style={s.clear}>
          <View style={s.top}>
            <View style={[s.dot, { backgroundColor: colors.safe }]} />
            <Text style={s.clearText}>{loud.length ? t("home.allClear", { names: calm.map((c) => c.title).join(", ") }) : t("home.quiet")}</Text>
          </View>
          {!loud.length && <Text style={s.clearNames}>{calm.map((c) => c.title).join(" · ")}</Text>}
          <Pressable accessibilityRole="button" accessibilityState={{ expanded: showCalm }} onPress={() => { tap(); setShowCalm(!showCalm); }} hitSlop={8}>
            <Text style={s.toggle}>{showCalm ? t("home.hideAll") : t("home.seeAll")}</Text>
          </Pressable>
        </View>
      )}
      {showCalm && calm.map((c, i) => (
        <Appear key={c.id} index={i}>
          <View
            accessible
            style={[s.card, c.level === "red" && s.cardRed, c.level === "yellow" && s.cardYellow]}
          >
            <View style={s.top}>
              <View style={s.dotWrap}>
                <PulseRing color={DOT[c.level]} size={10} active={c.level === "red" || c.level === "yellow"} />
                <View style={[s.dot, { backgroundColor: DOT[c.level] }]} />
              </View>
              <Text style={s.title}>{c.title}</Text>
            </View>
            <Text style={s.value}>{c.value}</Text>
            <Text style={s.detail}>{c.detail}</Text>
            <Text accessibilityRole="link" style={s.src} onPress={() => Linking.openURL(c.source_url)}>
              {c.source}{c.fetched_at ? ` · ${formatWhen(c.fetched_at, language)}` : ""}{c.is_stale ? ` · ${t("common.stale")}` : ""}
            </Text>
          </View>
        </Appear>
      ))}
      <Pressable accessibilityRole="button" accessibilityState={{ expanded: showLinks }} onPress={() => { tap(); setShowLinks(!showLinks); }} style={s.readyRow}>
        <Text style={s.readyText}>{t("home.readySum", { count: data.links.length })}</Text>
        <Text style={s.readyText}>{showLinks ? "−" : "+"}</Text>
      </Pressable>
      {showLinks && data.links.map((l) => (
        <Pressable
          key={l.id}
          accessibilityRole="link"
          onPress={() => { tap(); Linking.openURL(l.url); }}
          style={({ pressed }) => [s.link, { transform: [{ scale: pressed ? 0.98 : 1 }] }]}
        >
          <Text style={s.linkTitle}>{l.title} ↗</Text>
          <Text style={s.detail}>{l.detail}</Text>
        </Pressable>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { marginTop: 36 },
  h: { fontSize: 24, fontWeight: "600", color: colors.ink, marginBottom: 14, fontFamily: font.semibold },
  h2: { fontSize: 20, marginTop: 24, marginBottom: 10 },
  card: { backgroundColor: colors.white, borderRadius: 20, borderWidth: 1, borderColor: colors.line, padding: 16, marginBottom: 10, gap: 4, ...shadow },
  cardRed: { backgroundColor: "#fef4f3", borderColor: "#f5b9b3" },
  cardYellow: { backgroundColor: "#fef8ee", borderColor: "#f7d9a6" },
  top: { flexDirection: "row", alignItems: "center", gap: 10 },
  dotWrap: { width: 10, height: 10, alignItems: "center", justifyContent: "center" },
  dot: { width: 10, height: 10, borderRadius: 5 },
  title: { fontSize: 15, fontWeight: "600", color: colors.soft, fontFamily: font.semibold },
  value: { fontSize: 20, fontWeight: "600", color: colors.ink, fontFamily: font.semibold },
  detail: { fontSize: 15, lineHeight: 21, color: colors.soft, fontFamily: font.regular },
  src: { fontSize: 13, color: colors.muted, marginTop: 2, fontFamily: font.regular },
  link: { backgroundColor: "#0b16300D", borderRadius: 18, padding: 14, marginBottom: 8, gap: 2 },
  linkTitle: { fontSize: 16, fontWeight: "600", color: colors.ink, fontFamily: font.semibold },
  err: { fontSize: 15, color: colors.soft, marginTop: 24 },
  clear: { backgroundColor: "#ecf8f2", borderRadius: 20, borderWidth: 1, borderColor: "#c4ead6", padding: 16, marginBottom: 10, gap: 6 },
  clearText: { flex: 1, fontSize: 16, lineHeight: 22, fontWeight: "600", color: colors.ink, fontFamily: font.semibold },
  clearNames: { fontSize: 14, color: colors.soft, paddingLeft: 20, fontFamily: font.regular },
  toggle: { fontSize: 15, fontWeight: "600", color: colors.ink, textDecorationLine: "underline", paddingLeft: 20, paddingVertical: 4, fontFamily: font.semibold },
  readyRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", borderTopWidth: 1, borderColor: colors.line, marginTop: 20, paddingVertical: 16 },
  readyText: { fontSize: 18, fontWeight: "600", color: colors.ink, fontFamily: font.semibold },
});
