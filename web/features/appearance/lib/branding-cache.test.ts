import { describe, expect, it } from "vitest";
import { DEFAULT_BRANDING, type Branding } from "./branding";
import { BRANDING_KEY, brandingCache } from "./branding-cache";

function memoryStorage(limit = Infinity): Storage {
  const data = new Map<string, string>();
  return {
    get length() {
      return data.size;
    },
    clear: () => data.clear(),
    getItem: (key) => data.get(key) ?? null,
    key: (index) => [...data.keys()][index] ?? null,
    removeItem: (key) => void data.delete(key),
    setItem: (key, value) => {
      if (value.length > limit) throw new DOMException("full", "QuotaExceededError");
      data.set(key, value);
    },
  };
}

const CUSTOM: Branding = {
  preset: "corporate",
  name: "Acme Cloud",
  logo: "/api/v2/workspaces/acme/branding/logo?v=0a1b2c3d",
  primary: "#1F3D2B",
  accent: "#F59E0B",
  font: "serif",
  sidebarTop: "#14532D",
  sidebarBottom: "#052E16",
};

describe("brandingCache", () => {
  it("gives back what it saved", () => {
    const store = brandingCache(memoryStorage());
    store.save(CUSTOM);
    expect(store.load()).toEqual(CUSTOM);
  });

  it("starts from the default when nothing or something invalid is stored", () => {
    const storage = memoryStorage();
    expect(brandingCache(storage).load()).toEqual(DEFAULT_BRANDING);
    storage.setItem(BRANDING_KEY, "{not json");
    expect(brandingCache(storage).load()).toEqual(DEFAULT_BRANDING);
    storage.setItem(BRANDING_KEY, JSON.stringify({ ...CUSTOM, logo: "https://evil.test/x.svg" }));
    expect(brandingCache(storage).load()).toEqual(DEFAULT_BRANDING);
    storage.setItem(BRANDING_KEY, JSON.stringify({ ...CUSTOM, primary: "red;}body{x:y" }));
    expect(brandingCache(storage).load()).toEqual(DEFAULT_BRANDING);
  });

  it("falls back to the default preset when a stored one no longer exists", () => {
    const storage = memoryStorage();
    storage.setItem(BRANDING_KEY, JSON.stringify({ preset: "retired" }));
    expect(brandingCache(storage).load()).toEqual({ preset: "minimal" });
  });

  it("never throws on a full storage: losing the cache only costs a default paint", () => {
    const cache = brandingCache(memoryStorage(10));
    expect(() => cache.save(CUSTOM)).not.toThrow();
    expect(cache.load()).toEqual(DEFAULT_BRANDING);
  });
});
