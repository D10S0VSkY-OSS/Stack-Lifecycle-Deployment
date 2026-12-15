import { afterEach, describe, expect, it, vi } from "vitest";
import { apiKeysApi } from "./api-keys-v2";

afterEach(() => vi.unstubAllGlobals());

describe("API keys on v2", () => {
  it("creates in the workspace and shows the secret once", async () => {
    const urls: string[] = [];
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      urls.push(url.replace(/^.*\/api\/v2/, ""));
      return Response.json({ key: { id: "4", name: "ci", prefix: "sld_ab", revoked: false }, secret: "sld_abc" }, { status: 201 });
    }));
    expect(await apiKeysApi("acme").create(" ci ")).toEqual({ id: 4, name: "ci", prefix: "sld_ab", revoked: false, api_key: "sld_abc" });
    expect(urls).toEqual(["/workspaces/acme/api-keys"]);
  });
});
