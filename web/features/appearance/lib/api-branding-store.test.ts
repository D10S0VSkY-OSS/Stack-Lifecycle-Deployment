import { describe, expect, it, vi } from "vitest";
import { apiBrandingStore, type BrandingBody } from "./api-branding-store";
import { BrandingRefused } from "./branding-store";

const BODY: BrandingBody = {
  preset: "corporate",
  platform_name: "Acme Cloud",
  primary: "#1F3D2B",
  accent: null,
  background: null,
  text: null,
  font: "serif",
  sidebar_top: "#14532D",
  sidebar_bottom: "#052E16",
  logo_url: "/api/v2/workspaces/1b2c/branding/logo?v=0a1b2c3d",
  can_edit: false,
};

const answer = (body: unknown, status = 200) =>
  vi.fn<typeof fetch>().mockResolvedValue(Response.json(body, { status }));

describe("apiBrandingStore", () => {
  it("loads through the BFF and maps the API's fields", async () => {
    const fetcher = answer(BODY);
    const stored = await apiBrandingStore("acme", fetcher).load();
    expect(fetcher.mock.calls[0]![0]).toBe("/api/api/v2/workspaces/acme/branding");
    expect(stored).toEqual({
      canEdit: false,
      branding: {
        preset: "corporate",
        name: "Acme Cloud",
        logo: BODY.logo_url,
        primary: "#1F3D2B",
        font: "serif",
        sidebarTop: "#14532D",
        sidebarBottom: "#052E16",
      },
    });
  });

  it("saves the whole look as JSON, never the logo", async () => {
    const fetcher = answer({ ...BODY, can_edit: true });
    await apiBrandingStore("acme", fetcher).save({ preset: "volt", name: "X", logo: BODY.logo_url! });
    const init = fetcher.mock.calls[0]![1]!;
    expect(init.method).toBe("PUT");
    const sent = JSON.parse(String(init.body));
    expect(sent).toMatchObject({ preset: "volt", platform_name: "X", primary: null });
    expect(sent).not.toHaveProperty("logo");
  });

  it("uploads the logo as multipart without forcing a content type", async () => {
    const fetcher = answer(BODY);
    await apiBrandingStore("acme", fetcher).uploadLogo(new Blob(["x"], { type: "image/png" }));
    const [url, init] = fetcher.mock.calls[0]!;
    expect(url).toBe("/api/api/v2/workspaces/acme/branding/logo");
    expect(init!.body).toBeInstanceOf(FormData);
    expect(init!.headers).toBeUndefined();
  });

  it("turns the API's error code into a refusal", async () => {
    const fetcher = answer({ error: { code: "LOW_CONTRAST" } }, 422);
    await expect(apiBrandingStore("acme", fetcher).save({ preset: "volt" })).rejects.toEqual(
      new BrandingRefused("LOW_CONTRAST"),
    );
  });

  it("drops a logo URL that is not the API's own", async () => {
    const fetcher = answer({ ...BODY, logo_url: "https://evil.test/x.svg" });
    expect((await apiBrandingStore("acme", fetcher).load()).branding.preset).toBe("minimal");
  });

  it("refuses a workspace that could walk the proxy", () => {
    expect(() => apiBrandingStore("../users")).toThrow();
  });
});
