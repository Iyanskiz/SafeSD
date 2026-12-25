import Ionicons from "@expo/vector-icons/Ionicons";
import { Tabs } from "expo-router";
import { StatusBar } from "expo-status-bar";
import React from "react";
import { View, type ColorValue } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useTranslation } from "react-i18next";
import "../lib/i18n";
import { useMorningNotification } from "../lib/notifications";
import { SettingsProvider, useSettings } from "../lib/settings";
import { colors, font } from "../lib/theme";

const HIDDEN = { href: null, tabBarStyle: { display: "none" as const } };

function icon(name: React.ComponentProps<typeof Ionicons>["name"]) {
  // hidden from screen readers, the label carries the meaning
  return ({ color }: { color: ColorValue }) => (
    <Ionicons name={name} size={24} color={color as string} importantForAccessibility="no" accessibilityElementsHidden />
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
        <Tabs.Screen name="index" options={{ title: t("tabs.home"), tabBarIcon: icon("sunny-outline"), ...(settings.onboarded ? null : { tabBarStyle: { display: "none" as const } }) }} />
        <Tabs.Screen name="ask" options={{ title: t("tabs.ask"), tabBarIcon: icon("chatbubble-ellipses-outline") }} />
        <Tabs.Screen name="places" options={{ title: t("tabs.places"), tabBarIcon: icon("location-outline") }} />
        <Tabs.Screen name="settings" options={{ title: t("tabs.settings"), tabBarIcon: icon("settings-outline") }} />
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
