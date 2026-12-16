import * as Location from "expo-location";

// roughly san diego county, same box the backend uses. the app only covers inside it
const BBOX = { minLat: 32.5, maxLat: 33.55, minLon: -117.65, maxLon: -116.05 };
export const insideCounty = (lat: number, lon: number) =>
  lat >= BBOX.minLat && lat <= BBOX.maxLat && lon >= BBOX.minLon && lon <= BBOX.maxLon;

export type LocationResult =
  | { ok: true; lat: number; lon: number }
  | { ok: false; reason: "denied" | "outside" | "error" };

// foreground only. we round to 2 decimals (~1 km) on the phone too, so precise location never leaves the device
export async function getCurrentPlace(): Promise<LocationResult> {
  try {
    const perm = await Location.requestForegroundPermissionsAsync();
    if (perm.status !== "granted") return { ok: false, reason: "denied" };
    const pos = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
    const lat = Math.round(pos.coords.latitude * 100) / 100;
    const lon = Math.round(pos.coords.longitude * 100) / 100;
    return insideCounty(lat, lon) ? { ok: true, lat, lon } : { ok: false, reason: "outside" };
  } catch {
    return { ok: false, reason: "error" };
  }
}
