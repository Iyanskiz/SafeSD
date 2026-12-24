import React, { useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, TextInput, View } from "react-native";
import { Txt as Text } from "../components/Txt";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useTranslation } from "react-i18next";
import { Chip } from "../components/Chip";
import { ZipField } from "../components/ZipField";
import { confirmDelete } from "../lib/confirm";
import { getCurrentPlace } from "../lib/location";
import { PRESET_PLACES, useSettings } from "../lib/settings";
import { colors, font, MIN_TOUCH, radius } from "../lib/theme";
import type { SavedPlace } from "../lib/types";

// add, rename, delete (handoff screen 5). street address search and a map pin would need a geocoder or a map, so places come from gps, a zip or the list.
export default function Places() {
  const { settings, update, activePlace } = useSettings();
  const { t } = useTranslation();
  const insets = useSafeAreaInsets();
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [locating, setLocating] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const places = settings.places;
  const unsavedPresets = PRESET_PLACES.filter((p) => !places.some((x) => x.id === p.id));

  const add = (p: SavedPlace) => {
    if (places.some((x) => x.id === p.id)) { setMessage(t("places.already", { place: p.label })); return; }
    update({ places: [...places, p] });
    setMessage(t("places.added", { place: p.label }));
  };

  const addLocation = async () => {
    setLocating(true);
    setMessage(null);
    const res = await getCurrentPlace();
    setLocating(false);
    if (res.ok) add({ id: `custom-${Date.now()}`, label: t("places.myLocation"), lat: res.lat, lon: res.lon, preset: false });
    else setMessage(res.reason === "denied" ? t("onboarding.locDenied") : res.reason === "outside" ? t("onboarding.locOutside") : t("onboarding.locError"));
  };

  const saveName = (id: string) => {
    const label = draft.trim().slice(0, 40); // the backend caps labels at 40 characters
    if (label) update({ places: places.map((p) => (p.id === id ? { ...p, label } : p)) });
    setEditing(null);
  };

  const remove = (p: SavedPlace) => {
    if (places.length <= 1) { setMessage(t("places.keepOne")); return; }
    confirmDelete(t("places.deleteTitle", { place: p.label }), t("places.deleteBody"), t("places.delete"), t("places.cancel"), () => {
      const left = places.filter((x) => x.id !== p.id);
      update({ places: left, activePlaceId: activePlace?.id === p.id ? left[0].id : settings.activePlaceId });
    });
  };

  return (
    <ScrollView style={s.screen} contentContainerStyle={{ paddingTop: insets.top + 20, paddingHorizontal: 20, paddingBottom: 40 }} keyboardShouldPersistTaps="handled">
      <Text style={s.h1} accessibilityRole="header">{t("places.title")}</Text>
      <Text style={s.intro}>{t("places.intro")}</Text>

      <View style={{ marginTop: 20, gap: 12 }}>
        {places.map((p) => {
          const active = p.id === activePlace?.id;
          return (
            <View key={p.id} style={[s.card, active && s.cardActive]}>
              {editing === p.id ? (
                <View>
                  <TextInput value={draft} onChangeText={setDraft} maxLength={40} autoFocus accessibilityLabel={t("places.nameLabel")} style={s.input} onSubmitEditing={() => saveName(p.id)} />
                  <View style={s.row}>
                    <Pressable onPress={() => saveName(p.id)} accessibilityRole="button" style={s.btn}><Text style={s.btnText}>{t("places.save")}</Text></Pressable>
                    <Pressable onPress={() => setEditing(null)} accessibilityRole="button" style={s.btnGhost}><Text style={s.btnGhostText}>{t("places.cancel")}</Text></Pressable>
                  </View>
                </View>
              ) : (
                <View>
                  <Pressable onPress={() => update({ activePlaceId: p.id })} accessibilityRole="button" accessibilityState={{ selected: active }} style={{ minHeight: MIN_TOUCH, justifyContent: "center" }}>
                    <Text style={s.name}>{p.label}</Text>
                    {active && <Text style={s.active}>✓ {t("places.active")}</Text>}
                  </Pressable>
                  <View style={s.row}>
                    <Pressable onPress={() => { setDraft(p.label); setEditing(p.id); }} accessibilityRole="button" accessibilityLabel={`${t("places.rename")} ${p.label}`} style={s.btnGhost}>
                      <Text style={s.btnGhostText}>{t("places.rename")}</Text>
                    </Pressable>
                    <Pressable onPress={() => remove(p)} accessibilityRole="button" accessibilityLabel={`${t("places.delete")} ${p.label}`} style={s.btnGhost}>
                      <Text style={s.btnGhostText}>{t("places.delete")}</Text>
                    </Pressable>
                  </View>
                </View>
              )}
            </View>
          );
        })}
      </View>

      <Text style={s.h2} accessibilityRole="header">{t("places.addH")}</Text>
      <Pressable onPress={addLocation} disabled={locating} accessibilityRole="button" style={({ pressed }) => [s.btn, { alignSelf: "flex-start", marginTop: 12 }, pressed && { transform: [{ scale: 0.96 }] }]}>
        {locating ? <ActivityIndicator color={colors.white} /> : <Text style={s.btnText}>{t("places.addLocation")}</Text>}
      </Pressable>
      {message && <Text style={s.message} accessibilityLiveRegion="polite">{message}</Text>}

      <Text style={s.label}>{t("zip.or")}</Text>
      <ZipField onPlace={add} />

      <Text style={s.label}>{t("places.addPick")}</Text>
      {unsavedPresets.length === 0 ? (
        <Text style={s.intro}>{t("places.allAdded")}</Text>
      ) : (
        <View style={s.wrap}>
          {unsavedPresets.map((p) => (
            <Chip key={p.id} label={p.label} selected={false} fg={colors.blue} bg={colors.white} onPress={() => add(p)} />
          ))}
        </View>
      )}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  h1: { fontSize: 36, lineHeight: 38, fontWeight: "600", letterSpacing: -1, color: colors.ink, fontFamily: font.semibold },
  h2: { fontSize: 24, fontWeight: "600", color: colors.ink, marginTop: 36, fontFamily: font.semibold },
  intro: { fontSize: 17, lineHeight: 25, color: colors.soft, marginTop: 10, fontFamily: font.regular },
  label: { fontSize: 15, fontWeight: "600", color: colors.ink, marginTop: 24, fontFamily: font.semibold },
  card: { backgroundColor: colors.field, borderRadius: 24, padding: 16 },
  cardActive: { borderWidth: 3, borderColor: colors.blue },
  name: { fontSize: 22, fontWeight: "600", color: colors.ink, fontFamily: font.semibold },
  active: { fontSize: 15, fontWeight: "600", color: colors.blue, marginTop: 2, fontFamily: font.semibold },
  row: { flexDirection: "row", gap: 8, marginTop: 8, flexWrap: "wrap" },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: 10 },
  input: { minHeight: 52, borderRadius: radius, backgroundColor: colors.white, paddingHorizontal: 20, fontSize: 18, color: colors.ink, fontFamily: font.regular },
  btn: { minHeight: 48, borderRadius: radius, backgroundColor: colors.blue, paddingHorizontal: 22, alignItems: "center", justifyContent: "center", marginTop: 0 },
  btnText: { color: colors.white, fontSize: 16, fontWeight: "600", fontFamily: font.semibold },
  btnGhost: { minHeight: MIN_TOUCH, borderRadius: radius, backgroundColor: `${colors.blue}1F`, paddingHorizontal: 18, alignItems: "center", justifyContent: "center" },
  btnGhostText: { color: colors.blue, fontSize: 15, fontWeight: "600", fontFamily: font.semibold },
  message: { fontSize: 16, lineHeight: 23, color: colors.ink, marginTop: 12, fontFamily: font.regular },
});
