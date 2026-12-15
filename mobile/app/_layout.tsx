import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import React from "react";
import { View } from "react-native";
import "../lib/i18n";
import { SettingsProvider, useSettings } from "../lib/settings";
import { colors } from "../lib/theme";

function Gate() {
  const { ready } = useSettings();
  // blank blue (the splash color) until saved settings are read, so onboarding doesn't flash for returning users
  if (!ready) return <View style={{ flex: 1, backgroundColor: colors.blue }} />;
  return (
    <>
      <StatusBar style="dark" />
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.white } }} />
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
