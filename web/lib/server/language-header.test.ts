import { beforeEach, describe, expect, it, vi } from "vitest";

const jar = new Map<string, string>();
let browser = new Headers();
vi.mock("next/headers", () => ({
  cookies: async () => ({ get: (name: string) => (jar.has(name) ? { value: jar.get(name) } : undefined) }),
  headers: async () => browser,
}));

const { languageHeader } = await import("./bff");

describe("languageHeader", () => {
  beforeEach(() => {
    jar.clear();
    browser = new Headers({ "accept-language": "de-DE,de;q=0.9" });
  });

  it("sends the browser's languages when nothing was picked", async () => {
    expect(await languageHeader()).toEqual({ "accept-language": "de-DE,de;q=0.9" });
  });

  it("sends the sign-in page's pick in their place", async () => {
    jar.set("sld_locale", "pt");
    expect(await languageHeader()).toEqual({ "accept-language": "pt" });
  });

  it("ignores a cookie outside the allowlist", async () => {
    jar.set("sld_locale", "xx");
    expect(await languageHeader()).toEqual({ "accept-language": "de-DE,de;q=0.9" });
  });
});
