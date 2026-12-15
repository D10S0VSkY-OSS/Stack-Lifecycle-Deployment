import { afterEach, describe, expect, it, vi } from "vitest";
import { gitImportApi, providerOf } from "./git-import";

afterEach(() => vi.unstubAllGlobals());

function api(answer: unknown) {
  const urls: string[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    urls.push(url.replace(/^.*\/api\/v2/, ""));
    return Response.json(answer);
  }));
  return urls;
}

describe("git import on v2", () => {
  it("knows GitHub by its host; anything else is GitLab", () => {
    expect(providerOf("https://github.com/a/b")).toBe("github");
    expect(providerOf("https://git.example.com/a/b")).toBe("gitlab");
  });

  it("lists GitHub repos without a host and GitLab ones on the chosen server", async () => {
    const urls = api([{ name: "net", path: "acme/net", repo_url: "u", default_branch: "main" }]);
    const listing = await gitImportApi("acme").repos("github", "https://ignored", "acme", "");
    await gitImportApi("acme").repos("gitlab", "https://git.example.com", "infra", "n*");
    expect(listing.repos[0]?.name).toBe("net");
    expect(urls).toEqual([
      "/workspaces/acme/git-repos?provider=github&namespace=acme",
      "/workspaces/acme/git-repos?provider=gitlab&namespace=infra&host=https%3A%2F%2Fgit.example.com&pattern=n*",
    ]);
  });

  it("discovers a tree with the provider of its URL", async () => {
    const urls = api({ repo_url: "u", branch: "main", has_token: false, stacks: [] });
    await gitImportApi("acme").tree("https://github.com/a/b", "");
    expect(urls[0]).toBe("/workspaces/acme/git-trees?provider=github&repo_url=https%3A%2F%2Fgithub.com%2Fa%2Fb&branch=main");
  });
});
