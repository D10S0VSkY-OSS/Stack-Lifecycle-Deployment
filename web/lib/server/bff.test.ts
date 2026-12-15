import { describe, expect, it, vi } from "vitest";

vi.mock("next/headers", () => ({
  cookies: async () => ({ get: () => undefined }),
  headers: async () => new Headers(),
}));

const { isCrossSite, safeReturnPath } = await import("./bff");

describe("safeReturnPath", () => {
  it.each([
    "//evil.test", "/\\evil.test", "/\t/evil.test", "/\r\n/evil", "/%2f%2fevil.test",
    "/%5cevil", "https://evil.test", "javascript:x", "///evil", "/café", "", "/%09/x",
  ])("sends %j home", (unsafe) => expect(safeReturnPath(unsafe)).toBe("/"));

  it.each(["/", "/stacks", "/w/acme/deploys?tab=1#x", "/a%20b"])("keeps %j", (safe) =>
    expect(safeReturnPath(safe)).toBe(safe),
  );
});

describe("isCrossSite", () => {
  const req = (method: string, headers: Record<string, string>) =>
    new Request("http://127.0.0.1:3200/api/x", { method, headers });

  it("lets reads through and same-origin writes", () => {
    expect(isCrossSite(req("GET", { "sec-fetch-site": "cross-site" }))).toBe(false);
    expect(isCrossSite(req("POST", { "sec-fetch-site": "same-origin" }))).toBe(false);
    expect(isCrossSite(req("DELETE", { origin: "http://127.0.0.1:3200" }))).toBe(false);
  });

  it("refuses writes from other sites, same-site siblings and unknown origins", () => {
    expect(isCrossSite(req("POST", { "sec-fetch-site": "cross-site" }))).toBe(true);
    expect(isCrossSite(req("POST", { "sec-fetch-site": "same-site" }))).toBe(true);
    expect(isCrossSite(req("PATCH", { origin: "https://evil.test" }))).toBe(true);
    expect(isCrossSite(req("POST", {}))).toBe(true);
  });
});

describe("localRedirect", () => {
  it("keeps encoded return paths and refuses other hosts", async () => {
    const { localRedirect } = await import("./bff");
    const at = (path: string) => localRedirect(path).headers.get("location");
    expect(at("/auth/login?returnTo=%2Fw%2Facme")).toBe("/auth/login?returnTo=%2Fw%2Facme");
    expect(at("//evil.test")).toBe("/");
    expect(at("/\\evil.test")).toBe("/");
    expect(at("https://evil.test")).toBe("/");
  });
});
