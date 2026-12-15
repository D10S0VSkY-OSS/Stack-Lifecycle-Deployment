import { afterEach, describe, expect, it, vi } from "vitest";
import { integrationBody, integrationsApi, toIntegration } from "./integrations-v2";

const FORM = { name: "gl", provider: "gitlab", base_url: "https://gitlab.com", username: "", token: "t", squad: "*" };
const answer = (body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));

afterEach(() => vi.unstubAllGlobals());

describe("v2 integrations", () => {
  it("sends every project as [] and the chosen ones by slug", () => {
    expect(integrationBody(FORM, false)).toMatchObject({ projects: [], provider: "gitlab", token: "t" });
    expect(integrationBody({ ...FORM, squad: "a, b" }, false).projects).toEqual(["a", "b"]);
  });

  it("leaves the provider and a blank token out of an edit", () => {
    const body = integrationBody({ ...FORM, token: "" }, true);
    expect(body).not.toHaveProperty("provider");
    expect(body).not.toHaveProperty("token");
  });

  it("reads projects as the squads column and checks through /checks", async () => {
    const row = { id: "4", name: "gl", provider: "gitlab", base_url: null, username: null, projects: ["*"], has_token: true, extra_keys: [] };
    expect(toIntegration(row)).toMatchObject({ id: 4, squad: ["*"], token: "" });
    const fetcher = vi.fn(() => answer({ ok: true }));
    vi.stubGlobal("fetch", fetcher);
    await integrationsApi("acme").check(4);
    expect(String((fetcher.mock.calls[0] as unknown as [string])[0])).toBe("/api/api/v2/workspaces/acme/integrations/4/checks");
  });
});
