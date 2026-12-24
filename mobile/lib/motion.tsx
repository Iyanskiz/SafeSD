import React, { useEffect, useRef, useState } from "react";
import { AccessibilityInfo, Animated, Easing, Platform, type StyleProp, type ViewStyle } from "react-native";
import * as Haptics from "expo-haptics";

// native driver isn't available on web, so animations fall back to JS there
const native = Platform.OS !== "web";
const spring = Easing.bezier(0.32, 0.72, 0, 1);

// true when the person asked their phone for less motion; every animation here checks it
export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    AccessibilityInfo.isReduceMotionEnabled().then(setReduced).catch(() => {});
    const sub = AccessibilityInfo.addEventListener("reduceMotionChanged", setReduced);
    return () => sub.remove();
  }, []);
  return reduced;
}

// cards land one after another: fade in and rise a few pixels, staggered by index
export function Appear({ index = 0, children, style }: { index?: number; children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  const reduced = useReducedMotion();
  const v = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    if (reduced) { v.setValue(1); return; }
    Animated.timing(v, { toValue: 1, duration: 520, delay: Math.min(index, 6) * 60, easing: spring, useNativeDriver: native }).start();
  }, [reduced, index, v]);
  const translateY = v.interpolate({ inputRange: [0, 1], outputRange: [16, 0] });
  const scale = v.interpolate({ inputRange: [0, 1], outputRange: [0.97, 1] });
  return <Animated.View style={[style, { opacity: v, transform: [{ translateY }, { scale }] }]}>{children}</Animated.View>;
}

// a slow ring that grows out of a status dot while a place is on amber or red
export function PulseRing({ color, size, active }: { color: string; size: number; active: boolean }) {
  const reduced = useReducedMotion();
  const v = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    if (!active || reduced) { v.stopAnimation(); v.setValue(0); return; }
    const loop = Animated.loop(Animated.timing(v, { toValue: 1, duration: 2400, easing: Easing.out(Easing.quad), useNativeDriver: native }));
    loop.start();
    return () => loop.stop();
  }, [active, reduced, v]);
  if (!active || reduced) return null;
  const scale = v.interpolate({ inputRange: [0, 0.7, 1], outputRange: [1, 2.1, 2.1] });
  const opacity = v.interpolate({ inputRange: [0, 0.7, 1], outputRange: [0.5, 0, 0] });
  return (
    <Animated.View
      pointerEvents="none"
      style={{ position: "absolute", width: size, height: size, borderRadius: size / 2, backgroundColor: color, opacity, transform: [{ scale }] }}
    />
  );
}

// the status word lands with a small spring each time the level changes (remount it with a key)
export function SpringIn({ children }: { children: React.ReactNode }) {
  const reduced = useReducedMotion();
  const v = useRef(new Animated.Value(reduced ? 1 : 0)).current;
  useEffect(() => {
    if (reduced) { v.setValue(1); return; }
    Animated.spring(v, { toValue: 1, friction: 7, tension: 80, useNativeDriver: native }).start();
  }, [reduced, v]);
  const translateY = v.interpolate({ inputRange: [0, 1], outputRange: [14, 0] });
  return <Animated.View style={{ opacity: v, transform: [{ translateY }] }}>{children}</Animated.View>;
}

// a light tap under the finger on phones; nothing on web
export function tap() {
  if (Platform.OS === "web") return;
  Haptics.selectionAsync().catch(() => {});
}
// a firmer buzz when the day's level turns amber or red
export function warnBuzz(level: string) {
  if (Platform.OS === "web" || level === "green") return;
  Haptics.notificationAsync(level === "red" ? Haptics.NotificationFeedbackType.Warning : Haptics.NotificationFeedbackType.Success).catch(() => {});
}
