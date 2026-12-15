import { describe, expect, it } from "vitest";
import { format, translate } from "./i18n";

describe("message formatting", () => {
  it("fills named values", () => {
    expect(format("Hola {name}", { name: "Ana" })).toBe("Hola Ana");
  });

  it("picks the plural option and replaces #", () => {
    const template = "{count, plural, =0 {Avisos} one {# aviso} other {Avisos (#)}}";
    expect(format(template, { count: 0 })).toBe("Avisos");
    expect(format(template, { count: 1 })).toBe("1 aviso");
    expect(format(template, { count: 4 })).toBe("Avisos (4)");
  });

  it("returns the key when the message is missing", () => {
    expect(translate("assistant.nope")).toBe("assistant.nope");
  });
});
