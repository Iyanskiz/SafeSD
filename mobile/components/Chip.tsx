import React from "react";
import { Pressable, StyleSheet } from "react-native";
import { Txt as Text } from "./Txt";
import { font, MIN_TOUCH, radius } from "../lib/theme";
import { tap } from "../lib/motion";

// pill chip like the place and activity buttons on the web page: tinted when off, filled when on
export function Chip({ label, selected, fg, bg, onPress, large }: {
  label: string; selected: boolean; fg: string; bg: string; onPress: () => void; large?: boolean;
}) {
  return (
    <Pressable
      onPress={() => { tap(); onPress(); }}
      accessibilityRole="button"
      accessibilityState={{ selected }}
      style={({ pressed }) => [
        s.chip,
        large && s.large,
        { backgroundColor: selected ? fg : fg === "#ffffff" ? `${fg}22` : "#e6e9f0", transform: [{ scale: pressed ? 0.96 : 1 }] },
      ]}
    >
      <Text style={[s.text, large && s.textLarge, { color: selected ? bg : fg }]}>{label}</Text>
    </Pressable>
  );
}

const s = StyleSheet.create({
  chip: { minHeight: MIN_TOUCH, paddingHorizontal: 18, borderRadius: radius, justifyContent: "center" },
  large: { minHeight: 56, paddingHorizontal: 24 },
  text: { fontSize: 15, fontWeight: "600", fontFamily: font.semibold },
  textLarge: { fontSize: 18 },
});
