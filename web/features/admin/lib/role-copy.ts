import { useTranslations } from "@/lib/i18n-client";
import type { Role } from "../types";

/** Keys of the built-in roles, whose name and description come from messages. */
export const BUILTIN_ROLE_KEYS = ["owner", "admin", "developer", "service", "viewer", "auditor", "finops"];

type Copy = { label: string; description: string | null };

/** The name people read for a role: messages for built-ins, the API's for custom roles. */
export function useRoleCopy(): (role: Pick<Role, "key"> & Partial<Copy>) => Copy {
  const t = useTranslations("admin.roles.builtins");
  return (role) =>
    BUILTIN_ROLE_KEYS.includes(role.key)
      ? { label: t(`${role.key}.label`), description: t(`${role.key}.description`) }
      : { label: role.label ?? role.key, description: role.description ?? null };
}
