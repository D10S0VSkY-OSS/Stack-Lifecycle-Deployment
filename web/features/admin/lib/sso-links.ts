import { pathId } from "@/lib/path-id";
import { sld } from "@/lib/sld";

/** An external account linked to the signed-in user (LinkedIdentityOut). */
export interface LinkedIdentity {
  id: number;
  provider: string;
  email: string;
}

const BASE = "/api/v2/me/sso-identities";

/** The caller's own linked accounts; linking itself is a form POST to /auth/{provider}/link. */
export const ssoLinksApi = {
  list: () => sld<LinkedIdentity[]>(BASE),
  unlink: (id: number) => sld<void>(`${BASE}/${pathId(String(id))}`, { method: "DELETE" }),
};

/** Where the link form posts: the BFF starts the flow with this session's user. */
export const linkAction = (provider: string) => `/auth/${encodeURIComponent(provider)}/link`;
