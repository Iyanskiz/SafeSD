import React from "react";
import { StyleSheet, Text, type TextProps } from "react-native";
import { useSettings } from "../lib/settings";

// drop-in for Text. with the in-app "Large text" switch on, body text grows 25% (big headlines only 10%
// so they still fit). this stacks on top of the system font scaling, which RN already respects.
export function Txt({ style, ...rest }: TextProps) {
  const { settings } = useSettings();
  if (!settings.largeText) return <Text {...rest} style={style} />;
  const flat = StyleSheet.flatten(style) ?? {};
  const k = (flat.fontSize ?? 0) >= 40 ? 1.1 : 1.25;
  const grown = {
    ...(flat.fontSize ? { fontSize: flat.fontSize * k } : null),
    ...(flat.lineHeight ? { lineHeight: flat.lineHeight * k } : null),
  };
  return <Text {...rest} style={[style, grown]} />;
}
