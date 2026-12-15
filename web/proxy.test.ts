import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";
import { proxy } from "./proxy";

const visit = (path: string, cookie?: string) =>
  proxy(new NextRequest(`https://cs.example${path}`, { headers: cookie ? { cookie } : {} }));

describe("proxy", () => {
  it("sends a guest on the home to the landing, before the console is drawn", () => {
    expect(visit("/").headers.get("location")).toBe("https://cs.example/welcome");
  });
  it("sends a guest on any other console page to sign in, and back afterwards", () => {
    expect(visit("/deploys/1?tab=log").headers.get("location")).toBe(
      "https://cs.example/auth/login?returnTo=%2Fdeploys%2F1%3Ftab%3Dlog",
    );
  });
  it("lets a session through", () => {
    expect(visit("/", "sld_token=x").headers.get("location")).toBeNull();
  });
});
