import { describe, expect, it } from "vitest";
import { costLabel } from "./cost-label";

describe("costLabel", () => {
  it("says no estimate when nothing was estimated", () => {
    expect(costLabel(null)).toEqual({ kind: "none" });
    expect(costLabel({ currency: "USD" })).toEqual({ kind: "none" });
  });

  it("says it depends on usage instead of a bare zero", () => {
    expect(costLabel({ monthly: 0, usage_priced: 2 })).toEqual({ kind: "usage" });
    expect(costLabel({ monthly: 0, unpriced_count: 1 })).toEqual({ kind: "usage" });
  });

  it("shows the figure and how many resources had no price", () => {
    expect(costLabel({ monthly: 0 })).toEqual({ kind: "amount", monthly: 0, currency: "USD", unpriced: 0 });
    expect(costLabel({ monthly: 12.5, currency: "EUR", unpriced_count: 3 }))
      .toEqual({ kind: "amount", monthly: 12.5, currency: "EUR", unpriced: 3 });
  });
});
