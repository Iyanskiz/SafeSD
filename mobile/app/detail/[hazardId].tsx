import { useLocalSearchParams, useRouter } from "expo-router";
import React, { useEffect, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Txt as Text } from "../../components/Txt";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useTranslation } from "react-i18next";
import { getHazards } from "../../lib/api";
import { loadCache, saveCache } from "../../lib/cache";
import { formatDateTime, formatTime } from "../../lib/format";
import { useSettings } from "../../lib/settings";
import { colors, font, MIN_TOUCH, radius } from "../../lib/theme";
import type { Hazard, HazardsResponse, SavedPlace } from "../../lib/types";

// raw value, official text, start/end, fetched time and a link to the official source (handoff section 11, screen 3)
export default function HazardDetail() {
  const p = useLocalSearchParams<{ hazardId: string; placeId: string; label: string; lat: string; lon: string; preset: string }>();
  const { settings } = useSettings();
  const { t } = useTranslation();
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const [hazard, setHazard] = useState<Hazard | null>(null);
  const [state, setState] = useState<"loading" | "ok" | "missing" | "error">("loading");

  useEffect(() => {
    const place: SavedPlace = { id: p.placeId, label: p.label, lat: Number(p.lat), lon: Number(p.lon), preset: p.preset === "1" };
    const key = `hazards:${place.id}:${settings.demo}`;
    let alive = true;
    const show = (res: HazardsResponse) => {
      const found = res.hazards.find((h) => h.id === p.hazardId) ?? null;
      setHazard(found);
      setState(found ? "ok" : "missing");
    };
    (async () => {
      try {
        const res = await getHazards(place, settings.demo);
        if (!alive) return;
        saveCache(key, res);
        show(res);
      } catch {
        const cached = await loadCache<HazardsResponse>(key);
        if (!alive) return;
        cached ? show(cached.data) : setState("error");
      }
    })();
    return () => { alive = false; };
  }, [p.hazardId, p.placeId, p.label, p.lat, p.lon, p.preset, settings.demo]);

  const lang = settings.language;
  return (
    <ScrollView style={s.screen} contentContainerStyle={{ paddingTop: insets.top + 12, paddingBottom: insets.bottom + 48, paddingHorizontal: 20 }}>
      <Pressable onPress={() => router.back()} accessibilityRole="button" accessibilityLabel={t("common.back")} style={s.back}>
        <Text style={s.backText}>← {t("common.back")}</Text>
      </Pressable>

      {state === "loading" && <ActivityIndicator color={colors.blue} style={{ marginTop: 40 }} />}
      {state === "missing" && <Text style={s.body}>{t("detail.notFound")}</Text>}
      {state === "error" && <Text style={s.body}>{t("detail.loadErr")}</Text>}

      {hazard && (
        <View>
          <Text style={s.kicker}>
            {hazard.is_official_alert ? t("detail.official") : t("detail.derived")} · {t(`types.${hazard.type}`)} · {t(`sev.${hazard.severity}`)}
          </Text>
          <Text style={s.title} accessibilityRole="header">{hazard.title}</Text>
          {hazard.value !== null && (
            <Text style={s.value}>{hazard.value}{hazard.unit ? ` ${hazard.unit}` : ""}</Text>
          )}
          {/* official text is shown exactly as the source wrote it, in the source's language */}
          <Text style={s.body}>{hazard.summary}</Text>

          <View style={s.facts}>
            {hazard.starts_at && <Text style={s.fact}>{t("detail.starts")}: {formatDateTime(hazard.starts_at, lang)}</Text>}
            {hazard.ends_at && <Text style={s.fact}>{t("detail.ends")}: {formatDateTime(hazard.ends_at, lang)}</Text>}
            <Text style={s.fact}>{t("detail.source")}: {hazard.source}</Text>
            <Text style={s.fact}>{t("detail.checked", { time: formatTime(hazard.fetched_at, lang) })}</Text>
            {hazard.is_stale && <Text style={[s.fact, s.stale]}>{t("detail.stale")}</Text>}
          </View>

          <Pressable onPress={() => Linking.openURL(hazard.source_url)} accessibilityRole="link" style={({ pressed }) => [s.btn, pressed && { transform: [{ scale: 0.96 }] }]}>
            <Text style={s.btnText}>{t("detail.open")}</Text>
          </Pressable>
        </View>
      )}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  back: { minHeight: MIN_TOUCH, justifyContent: "center", alignSelf: "flex-start" },
  backText: { fontSize: 17, fontWeight: "600", color: colors.blue, fontFamily: font.semibold },
  kicker: { fontSize: 15, fontWeight: "600", color: colors.blue, marginTop: 12, fontFamily: font.semibold },
  title: { fontSize: 32, lineHeight: 36, fontWeight: "600", letterSpacing: -0.8, color: colors.ink, marginTop: 10, fontFamily: font.semibold },
  value: { fontSize: 44, fontWeight: "600", color: colors.blue, marginTop: 16, fontFamily: font.semibold },
  body: { fontSize: 18, lineHeight: 27, color: colors.ink, marginTop: 18, fontFamily: font.regular },
  facts: { marginTop: 24, gap: 6 },
  fact: { fontSize: 16, lineHeight: 24, color: colors.soft, fontFamily: font.regular },
  stale: { fontWeight: "600", color: colors.ink },
  btn: { marginTop: 32, minHeight: 48, borderRadius: radius, backgroundColor: colors.blue, alignItems: "center", justifyContent: "center", paddingHorizontal: 26, alignSelf: "flex-start" },
  btnText: { color: colors.white, fontSize: 17, fontWeight: "600", fontFamily: font.semibold },
});
