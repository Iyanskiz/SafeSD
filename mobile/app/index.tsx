import { Redirect, useRouter } from "expo-router";
import React from "react";
import { ActivityIndicator, RefreshControl, ScrollView, StyleSheet, View } from "react-native";
import { Txt as Text } from "../components/Txt";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { StatusBar } from "expo-status-bar";
import { useTranslation } from "react-i18next";
import { BriefingCard } from "../components/BriefingCard";
import { Chip } from "../components/Chip";
import { Plans } from "../components/Plans";
import { SourceFooter } from "../components/SourceFooter";
import { formatWhen } from "../lib/format";
import { useSettings } from "../lib/settings";
import { colors, font, levelTheme, radius } from "../lib/theme";
import { warnBuzz } from "../lib/motion";
import { WatchList } from "../components/WatchList";
import { getInsights, getWatch } from "../lib/api";
import { ACTIVITIES, type Activity } from "../lib/types";
import { useBriefing } from "../lib/useBriefing";

export default function Home() {
  const { settings, update, activePlace, chips } = useSettings();
  const { t } = useTranslation();
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const { briefing, loading, refreshing, offlineSince, failed, refresh } = useBriefing(
    settings.onboarded ? activePlace : null,
    settings.language,
    settings.activities,
    settings.demo,
  );

  // start the plans and watch list with the briefing instead of after it (the api shares the answer)
  React.useEffect(() => {
    if (!settings.onboarded || !activePlace) return;
    getInsights(activePlace, settings.language, settings.demo).catch(() => {});
    getWatch(activePlace, settings.language, settings.demo).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [settings.onboarded, activePlace?.id, activePlace?.lat, activePlace?.lon, settings.language, settings.demo]);

  // a buzz when today's level for this place turns amber or red (not on every refresh)
  const lastLevel = React.useRef<string | null>(null);
  React.useEffect(() => {
    const lv = briefing?.overall;
    if (!lv) return;
    if (lastLevel.current && lastLevel.current !== lv) warnBuzz(lv);
    lastLevel.current = lv;
  }, [briefing?.overall]);

  if (!settings.onboarded) return <Redirect href="/onboarding" />;

  // while there is no briefing yet, sit on the brand blue like the web hero; after that the status card takes today's colour.
  // only the card at the top is coloured, the rest of the screen stays white so a red day isn't a whole red screen
  const { bg, fg } = briefing ? levelTheme[briefing.overall] : { bg: colors.blue, fg: colors.white };
  const ink = colors.ink;

  const toggleActivity = (a: Activity) =>
    update({ activities: settings.activities.includes(a) ? settings.activities.filter((x) => x !== a) : [...settings.activities, a] });

  return (
    <View style={[s.screen, { backgroundColor: colors.bg }]}>
      {/* light icons on the blue loading card, dark on white, yellow and red */}
      <StatusBar style={briefing ? "dark" : "light"} />
      <ScrollView
        contentContainerStyle={{ paddingBottom: insets.bottom + 48 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={refresh} tintColor={ink} />}
      >
        <View style={[s.card, { backgroundColor: bg, paddingTop: insets.top + 20, borderColor: colors.line }]}>
        <Text style={[s.today, { color: fg }]} accessibilityRole="header">
          {t("home.todayIn")} {activePlace?.label}
        </Text>

        {chips.length > 1 ? (  // with one saved place the heading already names it
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={s.chips} accessibilityLabel={t("tabs.places")}>
            {chips.map((p) => (
              <Chip key={p.id} label={p.label} selected={p.id === activePlace?.id} fg={fg} bg={colors.white} large
                onPress={() => update({ activePlaceId: p.id })} />
            ))}
          </ScrollView>
        ) : <View style={{ height: 12 }} />}

        {(settings.demo || briefing?.demo_mode) && (
          <Text style={s.demoTag} accessibilityRole="text">{t("common.demoTag")}</Text>
        )}

        <View style={s.body}>
          {loading && !briefing ? (
            <View accessibilityLiveRegion="polite">
              <ActivityIndicator color={fg} />
              <Text style={[s.status, { color: fg }]}>{t("common.checking")}</Text>
            </View>
          ) : briefing ? (
            <>
              {offlineSince && <Text style={[s.offline, { color: bg, backgroundColor: fg }]}>{t("home.offline", { time: formatWhen(offlineSince, settings.language) })}</Text>}
              <BriefingCard
                briefing={briefing}
                onOpenItem={(id) =>
                  router.push({
                    pathname: "/detail/[hazardId]",
                    params: { hazardId: id, placeId: activePlace!.id, label: activePlace!.label, lat: String(activePlace!.lat), lon: String(activePlace!.lon), preset: activePlace!.preset ? "1" : "0" },
                  })
                }
              />
            </>
          ) : failed ? (
            <Text style={[s.status, { color: fg }]} accessibilityLiveRegion="polite">{t("home.loadErr")}</Text>
          ) : null}
        </View>
        </View>

        <View style={s.rest}>
        {briefing && (
          <>
            {activePlace && !offlineSince && <Plans place={activePlace} version={briefing.generated_at} fg={ink} />}
            {activePlace && !offlineSince && <WatchList place={activePlace} version={briefing.generated_at} />}
            <SourceFooter briefing={briefing} fg={ink} lang={settings.language} offlineSince={offlineSince} />
          </>
        )}

        <View style={s.section}>
          <Text style={[s.h3, { color: ink }]} accessibilityRole="header">{t("home.actsH")}</Text>
          <View style={s.wrap}>
            {ACTIVITIES.map((a) => (
              <Chip key={a} label={t(`acts.${a}`)} selected={settings.activities.includes(a)} fg={ink} bg={colors.white} onPress={() => toggleActivity(a)} />
            ))}
          </View>
        </View>

        {/* same Live / Demo switch as the web page, so the interview can show the "bad day" at Imperial Beach */}
        <View style={s.section}>
          <Text style={[s.h3, { color: ink }]} accessibilityRole="header">{t("common.dataMode")}</Text>
          <View style={s.wrap}>
            <Chip label={t("common.live")} selected={!settings.demo} fg={ink} bg={colors.white} onPress={() => update({ demo: false })} />
            <Chip label={t("common.demo")} selected={settings.demo} fg={ink} bg={colors.white} onPress={() => update({ demo: true })} />
          </View>
        </View>
        </View>
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1 },
  card: { paddingHorizontal: 20, paddingBottom: 28, borderBottomLeftRadius: 32, borderBottomRightRadius: 32, borderWidth: 1, borderTopWidth: 0 },
  rest: { paddingHorizontal: 20 },
  today: { fontSize: 22, fontWeight: "600", letterSpacing: -0.4, fontFamily: font.semibold },
  chips: { gap: 10, paddingVertical: 16 },
  demoTag: { alignSelf: "flex-start", fontSize: 15, fontWeight: "600", backgroundColor: colors.ink, color: colors.white, borderRadius: radius, paddingVertical: 4, paddingHorizontal: 12, overflow: "hidden", fontFamily: font.semibold },
  body: { marginTop: 16 },
  status: { fontSize: 20, lineHeight: 28, marginTop: 12, fontFamily: font.regular },
  offline: { alignSelf: "flex-start", fontSize: 15, fontWeight: "600", borderRadius: radius, paddingVertical: 6, paddingHorizontal: 14, marginBottom: 16, overflow: "hidden", fontFamily: font.semibold },
  section: { marginTop: 36 },
  h3: { fontSize: 17, fontWeight: "600", marginBottom: 10, fontFamily: font.semibold },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
});
