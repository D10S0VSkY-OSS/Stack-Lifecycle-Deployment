import { afterEach, describe, expect, it, vi } from "vitest";
import { governanceApi, policyBody, toPolicy } from "./governance-v2";

const answer = (body: unknown, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status }));
const POLICY = {
  id: "5", name: "ssh", template_key: "aws-open-ssh-rdp", params: {}, mode: "detect", provider: "aws",
  account_id: 3, region: null, project_id: "p", project: "platform", enabled: true,
};

const RUN = {
  id: "9", policy_id: "5", status: "SUCCESS", mode: "detect", matched_count: 1, acted_count: 0,
  username: "a", created_at: null,
};

afterEach(() => vi.unstubAllGlobals());

describe("v2 governance", () => {
  it("names the project instead of the squad", () => {
    expect(policyBody({ name: "ssh", squad: "platform", mode: "detect" })).toEqual({
      name: "ssh", mode: "detect", project: "platform",
    });
    expect(toPolicy(POLICY)).toMatchObject({ id: 5, squad: "platform", account_id: 3 });
  });

  it("runs a policy and reads its newest run", async () => {
    const fetcher = vi.fn((url: string) =>
      answer({ run_id: url.length }),
    );
    vi.stubGlobal("fetch", fetcher);
    const api = governanceApi("acme");
    await api.run(5);
    expect(toPolicy({ ...POLICY, last_run: RUN }).last_run).toMatchObject({ id: 9, policy_id: 5 });
    expect(String((fetcher.mock.calls[0] as unknown as [string])[0])).toBe(
      "/api/api/v2/workspaces/acme/governance/policies/5/runs",
    );
  });
});
