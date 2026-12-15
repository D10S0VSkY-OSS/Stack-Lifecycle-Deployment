// @vitest-environment jsdom
import { renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { useRoleCopy } from "./role-copy";

describe("role copy", () => {
  const copy = renderHook(() => useRoleCopy()).result.current;

  it("names built-in roles from messages", () => {
    expect(copy({ key: "viewer", label: "Viewer", description: null })).toEqual({
      label: "Lector",
      description: "Solo lectura en sus proyectos.",
    });
  });

  it("keeps the API's name for custom roles and the key when it has none", () => {
    expect(copy({ key: "platform_ro", label: "Platform", description: "x" }).label).toBe("Platform");
    expect(copy({ key: "unknown" }).label).toBe("unknown");
  });
});
