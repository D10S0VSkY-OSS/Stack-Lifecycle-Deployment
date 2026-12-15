import { parseBranding, type Branding } from "./branding";

export const BRANDING_KEY = "sld-branding";

/**
 * The last branding fetched from the API, so the first paint (and the sidebar name and
 * logo) need not wait for it. A cache only: the API is the source; a full storage or a
 * tampered value just means the default until the next fetch.
 */
export function brandingCache(storage: Storage) {
  return {
    load(): Branding {
      try {
        return parseBranding(JSON.parse(storage.getItem(BRANDING_KEY) ?? "null"));
      } catch {
        return parseBranding(null);
      }
    },
    save(branding: Branding) {
      try {
        storage.setItem(BRANDING_KEY, JSON.stringify(branding));
      } catch {
        // Losing the cache costs a brief default paint, nothing else.
      }
    },
  };
}
