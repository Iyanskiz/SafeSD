import { Tabs } from "expo-router";
import { StatusBar } from "expo-status-bar";
import React from "react";
import { View, type ColorValue } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { Txt as Text } from "../components/Txt";
import { useTranslation } from "react-i18next";
import "../lib/i18n";
import { useMorningNotification } from "../lib/notifications";
import { SettingsProvider, useSettings } from "../lib/settings";
import { colors, font } from "../lib/theme";

const HIDDEN = { href: null, tabBarStyle: { display: "none" as const } };

function icon(glyph: string) {
  // symbols instead of an icon package (no extra dependency). hidden from screen readers, the label carries the meaning
  return ({ color }: { color: ColorValue }) => (
    <Text style={{ fontSize: 22, color }} importantForAccessibility="no" accessibilityElementsHidden>{glyph}</Text>
  );
}

function Gate() {
  const { ready, settings } = useSettings();
  const { t } = useTranslation();
  useMorningNotification();
  const insets = useSafeAreaInsets();
  // blank blue (the splash color) until saved settings are read, so onboarding doesn't flash for returning users
  if (!ready) return <View style={{ flex: 1, backgroundColor: colors.blue }} />;
  return (
    <>
      <StatusBar style="dark" />
      <Tabs
        screenOptions={{
          headerShown: false,
          sceneStyle: { backgroundColor: colors.white },
          tabBarActiveTintColor: colors.blue,
          tabBarInactiveTintColor: colors.soft,
          tabBarLabelStyle: { fontSize: 13, fontWeight: "600", fontFamily: font.semibold },
          tabBarStyle: { backgroundColor: colors.white, borderTopColor: "#e2e2e2", height: 64 + insets.bottom, paddingTop: 4, paddingBottom: insets.bottom + 4 },
          tabBarItemStyle: { minHeight: 44 },
        }}
      >
        <Tabs.Screen name="index" options={{ title: t("tabs.home"), tabBarIcon: icon("☀"), ...(settings.onboarded ? null : { tabBarStyle: { display: "none" as const } }) }} />
        <Tabs.Screen name="ask" options={{ title: t("tabs.ask"), tabBarIcon: icon("?") }} />
        <Tabs.Screen name="places" options={{ title: t("tabs.places"), tabBarIcon: icon("⌖") }} />
        <Tabs.Screen name="settings" options={{ title: t("tabs.settings"), tabBarIcon: icon("⚙") }} />
        <Tabs.Screen name="onboarding/index" options={HIDDEN} />
        <Tabs.Screen name="detail/[hazardId]" options={HIDDEN} />
      </Tabs>
    </>
  );
}

export default function RootLayout() {
  return (
    <SettingsProvider>
      <Gate />
    </SettingsProvider>
  );
}
