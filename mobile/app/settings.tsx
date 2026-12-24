import React, { useState } from "react";
import { Linking, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Txt as Text } from "../components/Txt";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useTranslation } from "react-i18next";
import { Chip } from "../components/Chip";
import { API_URL } from "../lib/api";
import { askToNotify, canNotify } from "../lib/notifications";
import { useSettings } from "../lib/settings";
import { colors, font, MIN_TOUCH } from "../lib/theme";
import { ACTIVITIES, type Activity } from "../lib/types";

const TIMES = ["06:00", "07:00", "08:00", "09:00"];
const timeLabel = (v: string) => `${Number(v.slice(0, 2))}:00 AM`;

// language, activities, briefing time, large text, privacy and about / data sources (handoff screen 6)
export default function Settings() {
  const { settings, update } = useSettings();
  const { t } = useTranslation();
  const insets = useSafeAreaInsets();
  const toggle = (a: Activity) =>
    update({ activities: settings.activities.includes(a) ? settings.activities.filter((x) => x !== a) : [...settings.activities, a] });
  const [blocked, setBlocked] = useState(false);
  const turnOn = async () => {
    const ok = await askToNotify(t("notify.channel"));
    setBlocked(!ok);
    update({ notify: ok });
  };
  const lines = t("settings.privacyLines", { returnObjects: true }) as string[];
  const services = t("settings.services", { returnObjects: true }) as [string, string, string][];
  const on = { fg: colors.blue, bg: colors.white };

  return (
    <ScrollView style={s.screen} contentContainerStyle={{ paddingTop: insets.top + 20, paddingHorizontal: 20, paddingBottom: 48 }}>
      <Text style={s.h1} accessibilityRole="header">{t("settings.title")}</Text>

      <Text style={s.h2} accessibilityRole="header">{t("settings.language")}</Text>
      <View style={s.wrap}>
        <Chip label="English" selected={settings.language === "en"} {...on} onPress={() => update({ language: "en" })} />
        <Chip label="Español" selected={settings.language === "es"} {...on} onPress={() => update({ language: "es" })} />
      </View>

      <Text style={s.h2} accessibilityRole="header">{t("settings.activities")}</Text>
      <View style={s.wrap}>
        {ACTIVITIES.map((a) => (
          <Chip key={a} label={t(`acts.${a}`)} selected={settings.activities.includes(a)} {...on} onPress={() => toggle(a)} />
        ))}
      </View>

      <Text style={s.h2} accessibilityRole="header">{t("settings.time")}</Text>
      <View style={s.wrap}>
        {TIMES.map((v) => (
          <Chip key={v} label={timeLabel(v)} selected={settings.briefingTime === v} {...on} onPress={() => update({ briefingTime: v })} />
        ))}
      </View>
      {canNotify ? (
        <>
          <Text style={[s.body, { marginTop: 16 }]}>{t("notify.setting")}</Text>
          <View style={s.wrap}>
            <Chip label={t("settings.largeTextOn")} selected={settings.notify} {...on} onPress={turnOn} />
            <Chip label={t("settings.largeTextOff")} selected={!settings.notify} {...on} onPress={() => { setBlocked(false); update({ notify: false }); }} />
          </View>
          {blocked && (
            <Pressable onPress={() => Linking.openSettings()} accessibilityRole="link" style={{ minHeight: MIN_TOUCH, justifyContent: "center" }}>
              <Text style={[s.note, { color: colors.blue, textDecorationLine: "underline" }]}>{t("notify.blocked")}</Text>
            </Pressable>
          )}
          <Text style={s.note}>{t("notify.note")}</Text>
        </>
      ) : (
        <Text style={s.note}>{t("notify.web")}</Text>
      )}

      <Text style={s.h2} accessibilityRole="header">{t("settings.largeText")}</Text>
      <View style={s.wrap}>
        <Chip label={t("settings.largeTextOn")} selected={settings.largeText} {...on} onPress={() => update({ largeText: true })} />
        <Chip label={t("settings.largeTextOff")} selected={!settings.largeText} {...on} onPress={() => update({ largeText: false })} />
      </View>

      <Text style={s.h2} accessibilityRole="header">{t("settings.privacy")}</Text>
      <View style={{ gap: 10, marginTop: 10 }}>
        {lines.map((l) => (
          <Text key={l} style={s.body}>{l}</Text>
        ))}
      </View>

      <Text style={s.h2} accessibilityRole="header">{t("settings.about")}</Text>
      <Text style={[s.body, { marginTop: 10 }]}>{t("settings.aboutLine")}</Text>
      <Text style={[s.body, { fontWeight: "600", marginTop: 16, fontFamily: font.semibold }]}>{t("settings.thirdParties")}</Text>
      <View style={{ marginTop: 6 }}>
        {services.map(([name, what, url]) => (
          <Pressable key={name} onPress={() => Linking.openURL(url)} accessibilityRole="link" style={s.service}>
            <Text style={s.serviceName}>{name}</Text>
            <Text style={s.note}>{what}</Text>
          </Pressable>
        ))}
      </View>
      <Text style={[s.body, { marginTop: 16 }]}>{t("settings.emergency")}</Text>
      <Text style={s.note}>{t("disclaimer")}</Text>
      <Text style={[s.note, { marginTop: 12 }]}>SafeSD 0.1.0 · {API_URL}</Text>
    </ScrollView>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  h1: { fontSize: 36, lineHeight: 38, fontWeight: "600", letterSpacing: -1, color: colors.ink, fontFamily: font.semibold },
  h2: { fontSize: 22, fontWeight: "600", color: colors.ink, marginTop: 32, fontFamily: font.semibold },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: 12 },
  body: { fontSize: 17, lineHeight: 25, color: colors.ink, fontFamily: font.regular },
  note: { fontSize: 15, lineHeight: 22, color: colors.soft, marginTop: 8, fontFamily: font.regular },
  service: { minHeight: MIN_TOUCH, paddingVertical: 10, borderTopWidth: 1, borderTopColor: "#e2e2e2" },
  serviceName: { fontSize: 17, fontWeight: "600", color: colors.blue, textDecorationLine: "underline", fontFamily: font.semibold },
});
