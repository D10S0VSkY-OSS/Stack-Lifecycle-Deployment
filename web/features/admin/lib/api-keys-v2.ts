import { pathId, pathKey } from "@/lib/path-id";
import { sld, sldAll, type ApiKey } from "@/lib/sld";

/** An API key as /api/v2 answers it (ApiKeyOut). */
interface ApiKeyV2 {
  id: string;
  name: string;
  prefix: string;
  revoked: boolean;
}

export const toApiKey = (k: ApiKeyV2, secret?: string): ApiKey => ({
  id: Number(k.id),
  name: k.name,
  prefix: k.prefix,
  revoked: k.revoked,
  ...(secret ? { api_key: secret } : {}),
});

/** API keys of workspace `ws` (/api/v2); a key acts as you, inside this workspace only. */
export function apiKeysApi(ws: string) {
  const base = () => `/api/v2/workspaces/${pathKey(ws)}/api-keys`;
  return {
    list: async () => (await sldAll<ApiKeyV2>(base())).map((k) => toApiKey(k)),
    create: async (name: string) => {
      const made = await sld<{ key: ApiKeyV2; secret: string }>(base(), {
        method: "POST",
        body: JSON.stringify({ name: name.trim().slice(0, 100) }),
      });
      return toApiKey(made.key, made.secret);
    },
    revoke: (id: number) => sld(`${base()}/${pathId(String(id))}`, { method: "DELETE" }),
  };
}
