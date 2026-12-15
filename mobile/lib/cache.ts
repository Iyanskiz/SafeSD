import AsyncStorage from "@react-native-async-storage/async-storage";

// last good response per request, so the app still shows something offline (handoff: "offline cache")
export interface Cached<T> { data: T; savedAt: string }

export async function saveCache<T>(key: string, data: T): Promise<void> {
  try {
    await AsyncStorage.setItem(`safesd:cache:${key}`, JSON.stringify({ data, savedAt: new Date().toISOString() }));
  } catch {
    /* cache is best effort */
  }
}

export async function loadCache<T>(key: string): Promise<Cached<T> | null> {
  try {
    const raw = await AsyncStorage.getItem(`safesd:cache:${key}`);
    return raw ? (JSON.parse(raw) as Cached<T>) : null;
  } catch {
    return null;
  }
}
