import { useRouter } from "expo-router";
import React, { useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Txt as Text } from "../../components/Txt";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { StatusBar } from "expo-status-bar";
import { useTranslation } from "react-i18next";
import { Chip } from "../../components/Chip";
import { ZipField } from "../../components/ZipField";
import { getCurrentPlace } from "../../lib/location";
import { askToNotify } from "../../lib/notifications";
import { PRESET_PLACES, useSettings } from "../../lib/settings";
import { colors, font, MIN_TOUCH, radius } from "../../lib/theme";
import { ACTIVITIES, type Activity, type SavedPlace } from "../../lib/types";

type Step = "welcome" | "language" | "place" | "activities" | "time";
const STEPS: Step[] = ["welcome", "language", "place", "activities", "time"];
const TIMES = ["06:00", "07:00", "08:00", "09:00"];
const timeLabel = (v: string) => `${Number(v.slice(0, 2))}:00 AM`;

// flow A from the handoff: welcome, language, location, activities, briefing time, then Home.
// the phone asks for notification permission at the end; saying no just means no morning notification.
export default function Onboarding() {
  const { settings, update } = useSettings();
  const { t } = useTranslation();
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const [step, setStep] = useState<Step>("welcome");
  const [place, setPlace] = useState<SavedPlace | null>(null);
  const [activities, setActivities] = useState<Activity[]>(settings.activities);
  const [time, setTime] = useState(settings.briefingTime);
  const [finishing, setFinishing] = useState(false);
  const [locating, setLocating] = useState(false);
  const [locError, setLocError] = useState<string | null>(null);

  const idx = STEPS.indexOf(step);
  const next = () => setStep(STEPS[idx + 1]);
  const back = () => setStep(STEPS[idx - 1]);

  const useMyLocation = async () => {
    setLocating(true);
    setLocError(null);
    const res = await getCurrentPlace();
    setLocating(false);
    if (res.ok) setPlace({ id: "my-location", label: t("onboarding.myLocation"), lat: res.lat, lon: res.lon, preset: false });
    else setLocError(res.reason === "denied" ? t("onboarding.locDenied") : res.reason === "outside" ? t("onboarding.locOutside") : t("onboarding.locError"));
  };

  const finish = async () => {
    if (finishing) return;
    setFinishing(true);
    const notify = await askToNotify(t("notify.channel"));
    const chosen = place ?? PRESET_PLACES[0];
    update({ onboarded: true, activities, places: [chosen], activePlaceId: chosen.id, briefingTime: time, notify });
    router.replace("/");
  };

  const canNext = step !== "place" || place !== null;
  const onBlue = { fg: colors.white, bg: colors.blue };

  return (
    <View style={s.screen}>
      <StatusBar style="light" />
      <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ paddingTop: insets.top + 24, paddingBottom: insets.bottom + 32, paddingHorizontal: 20, flexGrow: 1 }}>
        {step !== "welcome" && (
          <View style={s.top}>
            <Pressable onPress={back} accessibilityRole="button" accessibilityLabel={t("common.back")} style={s.backBtn}>
              <Text style={s.backText}>← {t("common.back")}</Text>
            </Pressable>
            <Text style={s.stepText}>{t("onboarding.step", { n: idx, total: STEPS.length - 1 })}</Text>
          </View>
        )}

        {step === "welcome" && (
          <View style={s.center}>
            <Text style={s.display} accessibilityRole="header">{t("onboarding.welcomeH")}</Text>
            {/* the second headline is always Spanish, as on the web hero */}
            <Text style={[s.display, { color: colors.yellow }]} accessibilityLanguage="es">¿Seguro hoy?</Text>
            <Text style={s.lead}>{t("onboarding.welcomeP")}</Text>
            <Text style={s.small}>{t("onboarding.privacy")}</Text>
          </View>
        )}

        {step === "language" && (
          <View>
            <Text style={s.h2} accessibilityRole="header">{t("onboarding.langH")}</Text>
            <View style={s.wrap}>
              <Chip large label="English" selected={settings.language === "en"} {...onBlue} onPress={() => update({ language: "en" })} />
              <Chip large label="Español" selected={settings.language === "es"} {...onBlue} onPress={() => update({ language: "es" })} />
            </View>
          </View>
        )}

        {step === "place" && (
          <View>
            <Text style={s.h2} accessibilityRole="header">{t("onboarding.placeH")}</Text>
            <Text style={s.lead}>{t("onboarding.placeP")}</Text>
            <Pressable onPress={useMyLocation} accessibilityRole="button" disabled={locating} style={({ pressed }) => [s.btn, { marginTop: 20 }, pressed && { transform: [{ scale: 0.96 }] }]}>
              {locating ? <ActivityIndicator color={colors.blue} /> : <Text style={s.btnText}>{t("onboarding.useLocation")}</Text>}
            </Pressable>
            {locating && <Text style={s.small} accessibilityLiveRegion="polite">{t("onboarding.locating")}</Text>}
            {locError && <Text style={s.small} accessibilityLiveRegion="polite">{locError}</Text>}
            <Text style={[s.h3, { marginTop: 32, marginBottom: 0 }]}>{t("zip.or")}</Text>
            <ZipField onBlue onPlace={(p) => { setLocError(null); setPlace(p); }} />
            <Text style={[s.h3, { marginTop: 32 }]}>{t("onboarding.orPick")}</Text>
            <View style={s.wrap}>
              {PRESET_PLACES.map((p) => (
                <Chip key={p.id} label={p.label} selected={place?.id === p.id} {...onBlue} onPress={() => { setLocError(null); setPlace(p); }} />
              ))}
              {place && !place.preset && <Chip label={place.label} selected {...onBlue} onPress={() => {}} />}
            </View>
          </View>
        )}

        {step === "activities" && (
          <View>
            <Text style={s.h2} accessibilityRole="header">{t("onboarding.actsH")}</Text>
            <Text style={s.lead}>{t("onboarding.actsP")}</Text>
            <View style={[s.wrap, { marginTop: 20 }]}>
              {ACTIVITIES.map((a) => (
                <Chip key={a} label={t(`acts.${a}`)} selected={activities.includes(a)} {...onBlue}
                  onPress={() => setActivities((cur) => (cur.includes(a) ? cur.filter((x) => x !== a) : [...cur, a]))} />
              ))}
            </View>
          </View>
        )}

        {step === "time" && (
          <View>
            <Text style={s.h2} accessibilityRole="header">{t("onboarding.timeH")}</Text>
            <Text style={s.lead}>{t("onboarding.timeP")}</Text>
            <View style={[s.wrap, { marginTop: 20 }]}>
              {TIMES.map((v) => (
                <Chip key={v} large label={timeLabel(v)} selected={time === v} {...onBlue} onPress={() => setTime(v)} />
              ))}
            </View>
          </View>
        )}

        <View style={s.footer}>
          <Pressable
            onPress={step === "time" ? finish : next}
            disabled={!canNext}
            accessibilityRole="button"
            accessibilityState={{ disabled: !canNext }}
            style={({ pressed }) => [s.btn, !canNext && { opacity: 0.5 }, pressed && { transform: [{ scale: 0.96 }] }]}
          >
            <Text style={s.btnText}>{step === "welcome" ? t("onboarding.start") : step === "time" ? t("onboarding.finish") : t("common.next")}</Text>
          </Pressable>
        </View>
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.blue },
  top: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: 28 },
  backBtn: { minHeight: MIN_TOUCH, justifyContent: "center" },
  backText: { color: colors.white, fontSize: 17, fontWeight: "600", fontFamily: font.semibold },
  stepText: { color: colors.white, fontSize: 15, fontFamily: font.regular },
  center: { flex: 1, justifyContent: "center", paddingTop: 40 },
  display: { color: colors.white, fontSize: 64, lineHeight: 62, fontWeight: "600", letterSpacing: -2.5, fontFamily: font.semibold },
  h2: { color: colors.white, fontSize: 40, lineHeight: 42, fontWeight: "600", letterSpacing: -1.2, fontFamily: font.semibold },
  h3: { color: colors.white, fontSize: 17, fontWeight: "600", marginBottom: 10, fontFamily: font.semibold },
  lead: { color: colors.white, fontSize: 20, lineHeight: 28, marginTop: 16, fontFamily: font.regular },
  small: { color: colors.white, fontSize: 15, lineHeight: 22, marginTop: 14, fontFamily: font.regular },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 10, marginTop: 24 },
  footer: { marginTop: "auto", paddingTop: 32 },
  // white pill with blue text, same as the "on-blue" button on the web hero
  btn: { minHeight: 52, borderRadius: radius, backgroundColor: colors.white, alignItems: "center", justifyContent: "center", paddingHorizontal: 26, alignSelf: "flex-start" },
  btnText: { color: colors.blue, fontSize: 18, fontWeight: "600", fontFamily: font.semibold },
});
