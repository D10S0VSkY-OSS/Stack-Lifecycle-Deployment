import { afterEach, describe, expect, it, vi } from "vitest";
import { platformApi } from "./platform-api";

afterEach(() => vi.unstubAllGlobals());

type Call = { method: string; path: string; body: unknown };

function stub(answer: unknown, status = 200) {
  const calls: Call[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const body = init?.body ? JSON.parse(String(init.body)) : undefined;
    calls.push({ method: init?.method ?? "GET", path: url.replace(/^\/api/, ""), body });
    return status === 204 ? new Response(null, { status }) : Response.json(answer, { status });
  }));
  return calls;
}

const row = { id: "7", username: "ana", fullname: "Ana", email: "a@x.io", is_active: true, pending: false, role: ["developer"], squad: ["s"] };

describe("platform API on v2", () => {
  it("lists users from the keyset pages with numeric ids and no pending flag", async () => {
    const calls = stub({ items: [row], next_cursor: null });
    const { pending: _pending, ...plain } = row;
    expect(await platformApi.users()).toEqual([{ ...plain, id: 7 }]);
    expect(calls[0]?.path).toBe("/api/v2/platform/users?limit=200");
  });

  it("deactivates instead of deleting, and sets a password on its own route", async () => {
    const calls = stub(row);
    await platformApi.deactivateUser(7);
    expect(calls[0]).toMatchObject({ method: "POST", path: "/api/v2/platform/users/7/deactivation" });
    stub(null, 204);
    await expect(platformApi.setPassword(7, "N3w-pass!")).resolves.toBeUndefined();
  });

  it("approves or rejects a pending user", async () => {
    const calls = stub(row);
    await platformApi.approve(7, { role: ["developer"], squad: ["a"] });
    expect(calls[0]).toEqual({ method: "POST", path: "/api/v2/platform/pending-users/7/approval", body: { role: ["developer"], squad: ["a"] } });
    const gone = stub(null, 204);
    await platformApi.reject(7);
    expect(gone[0]).toMatchObject({ method: "DELETE", path: "/api/v2/platform/pending-users/7" });
  });

  it("sends the current password with the new one", async () => {
    const calls = stub(null, 204);
    await platformApi.changeMyPassword("old", "N3w-pass!");
    expect(calls[0]).toEqual({ method: "PUT", path: "/api/v2/me/password", body: { current_password: "old", new_password: "N3w-pass!" } });
  });

  it("reads roles, capabilities and settings in their v2 shapes", async () => {
    stub({ items: [{ id: "3", key: "viewer", label: "Viewer", description: null, capabilities: ["read"], builtin: true }], next_cursor: null });
    expect((await platformApi.roles())[0]?.id).toBe(3);
    stub({ capabilities: ["read"] });
    expect(await platformApi.capabilities()).toEqual(["read"]);
    stub({ items: [{ key: "K", category: "general", label: "K", secret: true, has_value: true, value: "***" }] });
    expect((await platformApi.settings())[0]?.value).toBe("***");
  });
});
