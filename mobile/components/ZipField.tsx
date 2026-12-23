import React, { useState } from "react";
import { Pressable, StyleSheet, TextInput, View } from "react-native";
import { useTranslation } from "react-i18next";
import { useSettings } from "../lib/settings";
import { colors, font, radius } from "../lib/theme";
import type { SavedPlace } from "../lib/types";
import { placeFromZip } from "../lib/zip";
import { Txt as Text } from "./Txt";

export function ZipField({ onPlace, onBlue }: { onPlace: (p: SavedPlace) => void; onBlue?: boolean }) {
  const { t } = useTranslation();
  const { settings } = useSettings();
  const [zip, setZip] = useState("");
  const [bad, setBad] = useState(false);
  const submit = () => {
    const p = placeFromZip(zip);
    setBad(!p);
    if (p) { onPlace(p); setZip(""); }
  };
  return (
    <View>
      <View style={s.row}>
        <TextInput
          value={zip}
          onChangeText={(v) => { setZip(v.replace(/\D/g, "").slice(0, 5)); setBad(false); }}
          onSubmitEditing={submit}
          keyboardType="number-pad"
          returnKeyType="done"
          placeholder={t("zip.ph")}
          placeholderTextColor={colors.soft}
          accessibilityLabel={t("zip.label")}
          style={[s.input, { fontSize: settings.largeText ? 22 : 18, backgroundColor: onBlue ? colors.white : colors.field }]}
        />
        <Pressable onPress={submit} disabled={zip.length < 5} accessibilityRole="button" accessibilityState={{ disabled: zip.length < 5 }}
          style={[s.btn, { backgroundColor: onBlue ? colors.white : colors.blue }, zip.length < 5 && { opacity: 0.5 }]}>
          <Text style={[s.btnText, { color: onBlue ? colors.blue : colors.white }]}>{t("zip.use")}</Text>
        </Pressable>
      </View>
      {bad && <Text style={[s.err, { color: onBlue ? colors.white : colors.ink }]} accessibilityLiveRegion="polite">{t("zip.bad")}</Text>}
    </View>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: "row", gap: 8, marginTop: 10 },
  input: { flex: 1, minWidth: 0, maxWidth: 220, minHeight: 52, borderRadius: radius, paddingHorizontal: 20, color: colors.ink, fontFamily: font.regular },
  btn: { minHeight: 52, borderRadius: radius, paddingHorizontal: 22, alignItems: "center", justifyContent: "center" },
  btnText: { fontSize: 17, fontWeight: "600", fontFamily: font.semibold },
  err: { fontSize: 16, lineHeight: 23, marginTop: 10, fontFamily: font.regular },
});
