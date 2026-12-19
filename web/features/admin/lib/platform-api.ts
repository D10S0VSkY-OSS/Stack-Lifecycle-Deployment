import { pathId } from "@/lib/path-id";
import { sld, sldAll, type SldUser } from "@/lib/sld";
import type { Role, SettingItem } from "../types";

/** Global rows for the platform admin: /api/v2/platform (ids come as strings). */
const BASE = "/api/v2/platform";

export interface PlatformUser extends Omit<SldUser, "id"> {
  id: string;
  pending: boolean;
}

interface PlatformRole extends Omit<Role, "id"> {
  id: string;
}

export interface UserFields {
  username?: string;
  fullname?: string;
  email?: string;
  is_active?: boolean;
  role?: string[];
  squad?: string[];
}

export const toUser = ({ pending: _pending, ...u }: PlatformUser): SldUser => ({ ...u, id: Number(u.id) });
export const toRole = (r: PlatformRole): Role => ({ ...r, id: Number(r.id) });

const send = <T>(method: string, path: string, body?: unknown) =>
  sld<T>(path, { method, ...(body === undefined ? {} : { body: JSON.stringify(body) }) });
const user = (id: number) => `${BASE}/users/${pathId(String(id))}`;
const pending = (id: number) => `${BASE}/pending-users/${pathId(String(id))}`;
const role = (id: number) => `${BASE}/roles/${pathId(String(id))}`;

export const platformApi = {
  usersPath: `${BASE}/users`,
  users: async () => (await sldAll<PlatformUser>(`${BASE}/users`)).map(toUser),
  createUser: async (fields: Required<Omit<UserFields, "is_active">> & { password: string }) =>
    toUser(await send<PlatformUser>("POST", `${BASE}/users`, fields)),
  updateUser: async (id: number, fields: UserFields) =>
    toUser(await send<PlatformUser>("PATCH", user(id), fields)),
  deactivateUser: async (id: number) =>
    toUser(await send<PlatformUser>("POST", `${user(id)}/deactivation`)),
  deleteUser: (id: number) => send<void>("DELETE", user(id)),
  setPassword: (id: number, password: string) =>
    send<void>("PUT", `${user(id)}/password`, { password }),
  pendingUsers: async () => (await sldAll<PlatformUser>(`${BASE}/pending-users`)).map(toUser),
  approve: async (id: number, choice: { role: string[]; squad: string[] }) =>
    toUser(await send<PlatformUser>("POST", `${pending(id)}/approval`, choice)),
  reject: (id: number) => send<void>("DELETE", pending(id)),
  roles: async () => (await sldAll<PlatformRole>(`${BASE}/roles`)).map(toRole),
  capabilities: async () =>
    (await sld<{ capabilities: string[] }>(`${BASE}/role-capabilities`)).capabilities,
  createRole: async (body: Omit<Role, "id" | "builtin">) =>
    toRole(await send<PlatformRole>("POST", `${BASE}/roles`, body)),
  updateRole: async (id: number, body: Partial<Omit<Role, "id" | "key" | "builtin">>) =>
    toRole(await send<PlatformRole>("PATCH", role(id), body)),
  deleteRole: (id: number) => send<void>("DELETE", role(id)),
  settings: async () => (await sld<{ items: SettingItem[] }>(`${BASE}/settings`)).items,
  updateSettings: (values: Record<string, string>) =>
    send<{ updated: string[] }>("PUT", `${BASE}/settings`, { values }),
  /** Your own password: the current one is required (403 when wrong, 429 when throttled). */
  changeMyPassword: (current_password: string, new_password: string) =>
    send<void>("PUT", "/api/v2/me/password", { current_password, new_password }),
};
