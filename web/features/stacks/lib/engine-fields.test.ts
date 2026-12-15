import { describe, expect, it } from "vitest";
import { ENGINE_FIELDS, writeOption } from "./engine-fields";
import { IAC_TYPES, parseEngineOptions } from "./engine-options";

describe("engine option fields", () => {
  it("covers every engine", () => {
    expect(Object.keys(ENGINE_FIELDS).sort()).toEqual([...IAC_TYPES].sort());
  });

  it("writes typed values the engine schema accepts, and drops empty ones", () => {
    let json = writeOption("{}", "backend_url", "s3://state");
    json = writeOption(json, "refresh", true);
    json = writeOption(json, "stack", "");
    expect(JSON.parse(json)).toEqual({ backend_url: "s3://state", refresh: true });
    expect(parseEngineOptions("pulumi", json).ok).toBe(true);
    expect(JSON.parse(writeOption(json, "refresh", undefined))).toEqual({ backend_url: "s3://state" });
  });
});
