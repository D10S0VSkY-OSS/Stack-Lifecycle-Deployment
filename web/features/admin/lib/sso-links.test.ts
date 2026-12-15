import { afterEach, describe, expect, it, vi } from "vitest";
import { linkAction, ssoLinksApi } from "./sso-links";

afterEach(() => vi.unstubAllGlobals());

describe("linked sign-in accounts", () => {
  it("lists and unlinks under /me on v2", async () => {
    const calls: string[] = [];
    vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
      calls.push(`${init?.method ?? "GET"} ${url}`);
      if (init?.method === "DELETE") return new Response(null, { status: 204 });
      return Response.json([{ id: 3, provider: "entra", email: "ana@example.com" }]);
    }));
    expect(await ssoLinksApi.list()).toEqual([{ id: 3, provider: "entra", email: "ana@example.com" }]);
    await ssoLinksApi.unlink(3);
    expect(calls).toEqual(["GET /api/api/v2/me/sso-identities", "DELETE /api/api/v2/me/sso-identities/3"]);
  });

  it("posts the link form to the BFF, never to the API", () => {
    expect(linkAction("entra")).toBe("/auth/entra/link");
  });
});
