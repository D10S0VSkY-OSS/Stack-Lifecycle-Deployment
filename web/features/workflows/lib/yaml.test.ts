import { describe, expect, it } from "vitest";
import { toYaml } from "./yaml";

describe("toYaml", () => {
  it("emits nested maps, lists and safe scalars", () => {
    const out = toYaml({
      name: "net",
      description: "a: b",
      definition: {
        environments: {
          app: { needs: ["network"], requiresApproval: true, variables: {}, count: 2 },
        },
      },
      tags: [{ k: "yes" }, "on"],
      empty: null,
    });
    expect(out).toBe(
      [
        "name: net",
        'description: "a: b"',
        "definition:",
        "  environments:",
        "    app:",
        "      needs:",
        "        - network",
        "      requiresApproval: true",
        "      variables: {}",
        "      count: 2",
        "tags:",
        '  - k: "yes"',
        '  - "on"',
        "empty: null",
        "",
      ].join("\n"),
    );
  });

  it("quotes numeric-looking and special strings", () => {
    expect(toYaml({ v: "1.6.5", w: "", x: "#c" })).toBe('v: "1.6.5"\nw: ""\nx: "#c"\n');
  });
});
