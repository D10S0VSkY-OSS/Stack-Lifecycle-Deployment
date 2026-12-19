import { describe, expect, it } from "vitest";
import { asks, complete, onlyAsked, tokenPage } from "./integration-needs";

const form = (provider: string, base_url = "", username = "") =>
  ({ name: "x", provider, base_url, username, token: "t", squad: "*" });

describe("what each integration needs", () => {
  it("asks GitHub and GitLab for a token and Jira for its site and email too", () => {
    expect(complete(form("github"))).toBe(true);
    expect(complete(form("gitlab"))).toBe(true);
    expect(complete(form("jira", "https://acme.atlassian.net"))).toBe(false);
    expect(complete(form("jira", "https://acme.atlassian.net", "ana@acme.com"))).toBe(true);
    expect(asks(form("gitlab"), "username")).toBe(false);
  });

  it("drops what was typed, or autofilled, for another provider", () => {
    expect(onlyAsked(form("github", "https://gitlab.acme.com", "admin"))).toMatchObject({ base_url: "", username: "" });
  });

  it("keeps showing an address stored before", () => {
    expect(asks(form("github"), "base_url", "https://github.com")).toBe(true);
  });

  it("creates the token in the person's own GitLab, never at an odd address", () => {
    expect(tokenPage(form("gitlab"))).toMatch(/^https:\/\/gitlab\.com\/-\//);
    expect(tokenPage(form("gitlab", "https://git.acme.com/"))).toMatch(/^https:\/\/git\.acme\.com\/-\//);
    expect(tokenPage(form("gitlab", "javascript:alert(1)"))).toBeNull();
  });
});
