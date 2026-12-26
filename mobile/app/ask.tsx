import { useRef, useState } from "react";
import { KeyboardAvoidingView, Linking, Platform, Pressable, ScrollView, StyleSheet, TextInput, View, type ScrollViewInstance } from "react-native";
import { Txt as Text } from "../components/Txt";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useTranslation } from "react-i18next";
import { Chip } from "../components/Chip";
import { ApiMessage, askSD } from "../lib/api";
import { formatTime } from "../lib/format";
import { useSettings } from "../lib/settings";
import { colors, font, MIN_TOUCH, radius } from "../lib/theme";
import type { AskAnswer, AskTurn, SavedPlace } from "../lib/types";

type Msg =
  | { id: number; from: "me"; text: string }
  | { id: number; from: "bot"; state: "wait" } 
  | { id: number; from: "bot"; state: "ok"; a: AskAnswer }
  | { id: number; from: "bot"; state: "err"; text: string };

// Ask SD (handoff flow C): answers come only from the current data for the selected place, with sources and times.
// the conversation is kept in memory only, nothing is stored.
export default function Ask() {
  const { settings, activePlace, chips, update } = useSettings();
  const { t } = useTranslation();
  const insets = useSafeAreaInsets();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const scroller = useRef<ScrollViewInstance>(null);
  const nextId = useRef(1);
  // sent with each question so follow-ups like "why?" work. starts over when the place, language or data changes
  const talk = useRef<{ key: string; turns: AskTurn[] }>({ key: "", turns: [] });

  const send = async (question: string, place: SavedPlace | null = activePlace) => {
    const q = question.trim();
    if (q.length < 2 || !place || busy) return;
    setText("");
    setBusy(true);
    const waitId = nextId.current + 1;
    setMsgs((m) => [...m, { id: nextId.current, from: "me", text: q }, { id: waitId, from: "bot", state: "wait" }]);
    nextId.current += 2;
    const setBot = (msg: Msg) => setMsgs((m) => m.map((x) => (x.id === waitId ? msg : x)));
    try {
      const key = `${place.id}|${settings.language}|${settings.demo}`;
      if (talk.current.key !== key) talk.current = { key, turns: [] };
      const mine = talk.current;
      const a = await askSD(place, q, settings.language, settings.demo, mine.turns.slice(-12));
      mine.turns.push({ role: "user", text: q }, { role: "assistant", text: [...a.alerts, a.answer].join(" ").slice(0, 2000) });
      setBot({ id: waitId, from: "bot", state: "ok", a });
    } catch (e) {
      // only a message the server wrote on purpose (rate limit) is shown as is; anything else gets the translated line
      setBot({ id: waitId, from: "bot", state: "err", text: e instanceof ApiMessage ? e.message : t("ask.err") });
    }
    setBusy(false);
    setTimeout(() => scroller.current?.scrollToEnd({ animated: true }), 50);
  };

  const suggestions = [t("ask.q1"), t("ask.q2"), t("ask.q3")];

  return (
    <KeyboardAvoidingView style={s.screen} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <ScrollView ref={scroller} contentContainerStyle={{ paddingTop: insets.top + 20, paddingHorizontal: 20, paddingBottom: 24 }} keyboardShouldPersistTaps="handled">
        <Text style={s.h1} accessibilityRole="header">{t("ask.title")}</Text>
        <Text style={s.intro}>{t("ask.intro")}</Text>

        <Text style={s.label}>{t("ask.asking", { place: activePlace?.label ?? "" })}</Text>
        {chips.length > 1 && (  // with one saved place the label already names it, so no picker
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={s.chips}>
            {chips.map((p) => (
              <Chip key={p.id} label={p.label} selected={p.id === activePlace?.id} fg={colors.blue} bg={colors.white} onPress={() => update({ activePlaceId: p.id })} />
            ))}
          </ScrollView>
        )}

        {msgs.length === 0 && (
          <View accessibilityRole="list">
            <Text style={s.label}>{t("ask.suggested")}</Text>
            <View style={s.wrap}>
              {suggestions.map((q) => (
                <Chip key={q} label={q} selected={false} fg={colors.blue} bg={colors.white} onPress={() => send(q)} />
              ))}
            </View>
          </View>
        )}

        <View style={{ gap: 12, marginTop: 20 }} accessibilityLiveRegion="polite">
          {msgs.map((m) =>
            m.from === "me" ? (
              <View key={m.id} style={s.me} accessible accessibilityLabel={`${t("ask.you")}: ${m.text}`}>
                <Text style={s.meText}>{m.text}</Text>
              </View>
            ) : m.state === "wait" ? (
              <View key={m.id} style={s.bot}><Text style={s.botText}>{t("ask.thinking")}</Text></View>
            ) : m.state === "err" ? (
              <View key={m.id} style={s.bot}><Text style={s.botText}>{m.text}</Text></View>
            ) : (
              <View key={m.id} style={s.bot} accessible={false}>
                {/* red level alerts always above the answer, from reviewed templates */}
                {m.a.alerts.map((x) => (
                  <Text key={x} style={s.alert}>▲ {x}</Text>
                ))}
                <Text style={s.botText}>{m.a.answer}</Text>
                <View style={s.wrap}>
                  {m.a.sources.map((src) => (
                    <Pressable key={src.name} accessibilityRole="link" onPress={() => Linking.openURL(src.url)} style={s.source}
                      accessibilityLabel={t("ask.source", { name: src.name, time: formatTime(src.fetched_at, settings.language) })}>
                      <Text style={s.sourceText}>{src.name} · {formatTime(src.fetched_at, settings.language)}</Text>
                    </Pressable>
                  ))}
                </View>
                {m.a.answered_by === "ai" || m.a.answered_by === "rules" ? (
                  <Text style={s.small}>{m.a.answered_by === "ai" ? t("ask.ai") : t("ask.rules")}</Text>
                ) : null}
                <Text style={s.small}>{m.a.disclaimer}</Text>
              </View>
            ),
          )}
        </View>
      </ScrollView>

      <View style={[s.bar, { paddingBottom: 12 }]}>
        <TextInput
          value={text}
          onChangeText={setText}
          placeholder={t("ask.ph")}
          placeholderTextColor={colors.soft}
          maxLength={300}
          returnKeyType="send"
          onSubmitEditing={() => send(text)}
          accessibilityLabel={t("ask.ph")}
          style={s.input}
        />
        <Pressable onPress={() => send(text)} disabled={busy || text.trim().length < 2} accessibilityRole="button" accessibilityLabel={t("ask.send")}
          style={({ pressed }) => [s.send, (busy || text.trim().length < 2) && { opacity: 0.5 }, pressed && { transform: [{ scale: 0.96 }] }]}>
          <Text style={s.sendText}>{t("ask.send")}</Text>
        </Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  h1: { fontSize: 36, lineHeight: 38, fontWeight: "600", letterSpacing: -1, color: colors.ink, fontFamily: font.semibold },
  intro: { fontSize: 17, lineHeight: 25, color: colors.soft, marginTop: 10, fontFamily: font.regular },
  label: { fontSize: 15, fontWeight: "600", color: colors.ink, marginTop: 22, fontFamily: font.semibold },
  chips: { gap: 8, paddingVertical: 10 },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: 10 },
  me: { alignSelf: "flex-end", maxWidth: "88%", backgroundColor: colors.blue, borderRadius: 24, borderBottomRightRadius: 6, padding: 14 },
  meText: { color: colors.white, fontSize: 17, lineHeight: 24, fontFamily: font.regular },
  bot: { alignSelf: "flex-start", maxWidth: "94%", backgroundColor: colors.field, borderRadius: 24, borderBottomLeftRadius: 6, padding: 14, gap: 8 },
  botText: { color: colors.ink, fontSize: 17, lineHeight: 25, fontFamily: font.regular },
  alert: { color: colors.ink, fontSize: 16, lineHeight: 23, fontWeight: "700", fontFamily: font.semibold },
  source: { minHeight: MIN_TOUCH, justifyContent: "center", paddingHorizontal: 14, borderRadius: radius, backgroundColor: colors.white },
  sourceText: { color: colors.blue, fontSize: 14, fontWeight: "600", fontFamily: font.semibold },
  small: { color: colors.soft, fontSize: 14, lineHeight: 20, fontFamily: font.regular },
  bar: { flexDirection: "row", gap: 8, paddingHorizontal: 16, paddingTop: 10, borderTopWidth: 1, borderTopColor: "#e2e2e2", backgroundColor: colors.white },
  input: { flex: 1, minWidth: 0, minHeight: 52, borderRadius: radius, backgroundColor: colors.field, paddingHorizontal: 20, fontSize: 17, color: colors.ink, fontFamily: font.regular },
  send: { minHeight: 52, borderRadius: radius, backgroundColor: colors.blue, paddingHorizontal: 22, alignItems: "center", justifyContent: "center" },
  sendText: { color: colors.white, fontSize: 17, fontWeight: "600", fontFamily: font.semibold },
});
