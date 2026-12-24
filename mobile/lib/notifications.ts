import * as Notifications from "expo-notifications";
import { useEffect } from "react";
import { Platform } from "react-native";
import { useTranslation } from "react-i18next";
import { useSettings } from "./settings";

// one local notification a day at the chosen time. it's scheduled on the phone, so no push token and nothing on our server.
// it can't know tomorrow's data ahead of time, so it only says the briefing is ready. never put a status in it.
const ID = "morning-briefing";
const CHANNEL = "briefing";
export const canNotify = Platform.OS !== "web";

if (canNotify) {
  Notifications.setNotificationHandler({
    handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: false, shouldSetBadge: false }),
  });
}

async function ensureChannel(name: string): Promise<void> {
  // android 13+ only shows the permission prompt once a channel exists
  if (Platform.OS === "android") {
    await Notifications.setNotificationChannelAsync(CHANNEL, { name, importance: Notifications.AndroidImportance.DEFAULT });
  }
}

/** asks once. false = the person said no (or this is the web build) */
export async function askToNotify(channelName: string): Promise<boolean> {
  if (!canNotify) return false;
  try {
    await ensureChannel(channelName);
    return (await Notifications.requestPermissionsAsync()).granted;
  } catch {
    return false;
  }
}

async function sync(on: boolean, time: string, text: { title: string; body: string; channel: string }): Promise<void> {
  await Notifications.cancelScheduledNotificationAsync(ID).catch(() => {});
  if (!on || !(await Notifications.getPermissionsAsync()).granted) return;
  await ensureChannel(text.channel);
  const [hour, minute] = time.split(":").map(Number);
  await Notifications.scheduleNotificationAsync({
    identifier: ID,
    content: { title: text.title, body: text.body },
    trigger: { type: Notifications.SchedulableTriggerInputTypes.DAILY, hour, minute, channelId: CHANNEL },
  });
}

// syncs run one after another, so a quick double tap on two times can't leave the older one scheduled
let queue: Promise<void> = Promise.resolve();

/** keeps the scheduled notification matching the settings: time, on/off, language and place */
export function useMorningNotification(): void {
  const { ready, settings, activePlace } = useSettings();
  const { t } = useTranslation();
  const on = settings.onboarded && settings.notify;
  const title = t("notify.title", { lng: settings.language });
  const body = t("notify.body", { lng: settings.language, place: activePlace?.label ?? "San Diego" });
  const channel = t("notify.channel", { lng: settings.language });
  useEffect(() => {
    if (!ready || !canNotify) return;
    queue = queue
      .then(() => sync(on, settings.briefingTime, { title, body, channel }))
      .catch((e) => console.warn("morning notification not scheduled", e));
  }, [ready, on, settings.briefingTime, title, body, channel]);
}
