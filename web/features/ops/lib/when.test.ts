import { describe, expect, it } from "vitest";
import { calendar, fromNow, utcIso, whenLabel } from "./when";

const now = new Date(2026, 11, 7, 10, 0).getTime(); // local time, as the browser reads it

describe("when", () => {
  it("speaks relatively", () => {
    expect(fromNow(now + 3 * 3_600_000, now)).toBe("dentro de 3 horas");
    expect(fromNow(now - 3 * 86_400_000, now)).toBe("hace 3 días");
    expect(fromNow(now - 2 * 86_400_000, now)).toBe("anteayer");
  });

  it("names tomorrow and the time", () => {
    const tomorrow = new Date(2026, 11, 8, 6, 0).getTime();
    expect(calendar(tomorrow, now)).toBe("mañana 06:00");
    expect(whenLabel(new Date(tomorrow).toISOString(), now)).toBe("dentro de 20 horas · mañana 06:00");
    const later = new Date(2026, 11, 9, 20, 0).getTime();
    expect(whenLabel(new Date(later).toISOString(), now)).toBe("mié, 9 dic 20:00");
  });

  it("reads naive API dates as UTC", () => {
    expect(utcIso("2026-12-07T10:00:00")).toBe("2026-12-07T10:00:00Z");
    expect(utcIso("2026-12-07T10:00:00Z")).toBe("2026-12-07T10:00:00Z");
  });
});
