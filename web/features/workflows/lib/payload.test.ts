import { describe, expect, it } from "vitest";
import { MAX_IMPORT_BYTES, payloadFromForm, payloadFromImport } from "./payload";

const env = { environments: { a: { stack_name: "aws_x", environment: "dev" } } };

describe("workflow payloads", () => {
  it("validates the form", () => {
    const ok = payloadFromForm({
      name: " w ",
      squad: "s1",
      description: "",
      definition: JSON.stringify(env),
    });
    expect(ok).toEqual({ ok: true, payload: { name: "w", squad: "s1", description: "", definition: env } });
    expect(payloadFromForm({ name: "w", squad: "s", description: "", definition: "{" })).toEqual({
      ok: false,
      error: "invalidJson",
    });
    expect(
      payloadFromForm({ name: "w", squad: "s", description: "", definition: '{"environments":{}}' }),
    ).toEqual({ ok: false, error: "noEnvironments" });
    expect(payloadFromForm({ name: "", squad: "s", description: "", definition: JSON.stringify(env) }))
      .toEqual({ ok: false, error: "required" });
  });

  it("imports a full export or a bare definition", () => {
    const full = payloadFromImport(JSON.stringify({ name: "n", squad: "q", definition: env }), "x");
    expect(full).toMatchObject({ ok: true, payload: { name: "n", squad: "q" } });
    const bare = payloadFromImport(JSON.stringify(env), "fallback");
    expect(bare).toMatchObject({
      ok: true,
      payload: { name: "imported-workflow", squad: "fallback", definition: env },
    });
    expect(payloadFromImport("nope", "x")).toEqual({ ok: false, error: "importInvalid" });
  });

  it("imports YAML and refuses custom tags, alias bombs and huge files", () => {
    const yaml = "name: y\nsquad: q\ndefinition:\n  environments:\n    a: {stack_name: aws_x, environment: dev}\n";
    expect(payloadFromImport(yaml, "x")).toMatchObject({ ok: true, payload: { name: "y", definition: env } });
    expect(payloadFromImport("a: !!js/function 'x'\n", "x")).toEqual({ ok: false, error: "importInvalid" });
    const bomb = ["a: &a [x, x, x, x, x, x, x, x, x]", ...Array.from({ length: 9 }, (_, i) =>
      `${String.fromCharCode(98 + i)}: &${String.fromCharCode(98 + i)} [${Array(9).fill(`*${String.fromCharCode(97 + i)}`).join(", ")}]`)].join("\n");
    expect(payloadFromImport(bomb, "x")).toEqual({ ok: false, error: "importInvalid" });
    expect(payloadFromImport("x".repeat(MAX_IMPORT_BYTES + 1), "x")).toEqual({ ok: false, error: "importTooLarge" });
  });
});
