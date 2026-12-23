import zips from "./sdZips.json";
import type { SavedPlace } from "./types";

// san diego county zip -> [city, lat, lon], centers rounded to 2 decimals. bundled so a zip never goes to a geocoder.
// from the "zipcodes" npm package (BSD), filtered to the county
const TABLE = zips as unknown as Record<string, [string, number, number]>;

export function placeFromZip(zip: string): SavedPlace | null {
  const hit = Object.prototype.hasOwnProperty.call(TABLE, zip) ? TABLE[zip] : null;
  return hit ? { id: `zip-${zip}`, label: `${hit[0]} ${zip}`, lat: hit[1], lon: hit[2], preset: false } : null;
}
