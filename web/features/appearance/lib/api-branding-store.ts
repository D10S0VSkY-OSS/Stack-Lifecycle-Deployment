import { pathKey } from "@/lib/path-id";
import { parseBranding, type Branding } from "./branding";
import { BrandingRefused, type BrandingStore, type StoredBranding } from "./branding-store";

/** `/api/v2/workspaces/{ws}/branding` as the API answers it. */
export type BrandingBody = {
  preset: string;
  platform_name: string | null;
  primary: string | null;
  accent: string | null;
  background: string | null;
  text: string | null;
  font: string | null;
  sidebar_top: string | null;
  sidebar_bottom: string | null;
  logo_url: string | null;
  can_edit: boolean;
};

const orUndefined = <T,>(value: T | null | undefined) => value ?? undefined;

export function fromBody(body: BrandingBody): StoredBranding {
  const branding = parseBranding({
    preset: body.preset,
    name: orUndefined(body.platform_name),
    logo: orUndefined(body.logo_url),
    primary: orUndefined(body.primary),
    accent: orUndefined(body.accent),
    background: orUndefined(body.background),
    text: orUndefined(body.text),
    font: orUndefined(body.font),
    sidebarTop: orUndefined(body.sidebar_top),
    sidebarBottom: orUndefined(body.sidebar_bottom),
  });
  return { branding, canEdit: body.can_edit };
}

export const toBody = (b: Branding) => ({
  preset: b.preset,
  platform_name: b.name ?? null,
  primary: b.primary ?? null,
  accent: b.accent ?? null,
  background: b.background ?? null,
  text: b.text ?? null,
  font: b.font ?? null,
  sidebar_top: b.sidebarTop ?? null,
  sidebar_bottom: b.sidebarBottom ?? null,
});

type Fetch = typeof fetch;

/** The API adapter, through the BFF proxy (`/api` + API path; the cookie becomes the Bearer). */
export function apiBrandingStore(ws: string, fetcher: Fetch = fetch): BrandingStore {
  const base = `/api/api/v2/workspaces/${pathKey(ws)}/branding`;
  async function call(path: string, init?: RequestInit): Promise<StoredBranding> {
    const response = await fetcher(base + path, { credentials: "include", ...init });
    const body = await response.json().catch(() => null);
    if (!response.ok) throw new BrandingRefused(body?.error?.code ?? `HTTP_${response.status}`);
    return fromBody(body as BrandingBody);
  }
  return {
    load: () => call(""),
    save: (branding) =>
      call("", {
        method: "PUT",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(toBody(branding)),
      }),
    uploadLogo: (file) => {
      const form = new FormData();
      form.append("logo", file);
      // No content-type: the browser writes the multipart boundary.
      return call("/logo", { method: "PUT", body: form });
    },
    removeLogo: () => call("/logo", { method: "DELETE" }),
  };
}
