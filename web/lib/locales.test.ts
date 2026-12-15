import { describe, expect, it } from "vitest";
import { browserLocale, initialLocale } from "./locales";

describe("browserLocale (same rule as the API)", () => {
  it.each([
    ["fr-FR,fr;q=0.9,en;q=0.8", "fr"],
    ["it-IT,de;q=0.5,en;q=0.7", "en"],
    ["pt-BR", "pt"],
    ["en;q=0, de", "de"],
    ["it, ja", undefined],
    ["", undefined],
    ["de;q=oops, fr", "fr"],
  ])("%s -> %s", (header, expected) => {
    expect(browserLocale(header)).toBe(expected);
  });

  it("the sign-in pick beats the browser; nothing known is Spanish", () => {
    expect(initialLocale("de", "fr")).toBe("de");
    expect(initialLocale("xx", "fr")).toBe("fr");
    expect(initialLocale(undefined, null)).toBe("es");
  });
});
