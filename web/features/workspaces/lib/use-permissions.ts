"use client";

import { useQuery } from "@tanstack/react-query";
import { pathKey } from "@/lib/path-id";
import { sld } from "@/lib/sld";
import { useWorkspaces } from "./use-workspaces";

/** What the API says the person may do in the active workspace. */
export type MyPermissions = { somewhere: string[]; workspace: string[] };
/** A permission held in at least one scope, or (`workspace`) over the whole workspace. */
export type Needs = { permission: string; workspace?: boolean };

/** Whether `needs` is held; nothing needed is always allowed, unknown is never. */
export function holds(held: MyPermissions | undefined, needs?: Needs): boolean {
  if (!needs) return true;
  const list = needs.workspace ? held?.workspace : held?.somewhere;
  return Boolean(list?.includes(needs.permission));
}

/**
 * UX only: hides what the API would refuse (every route still checks). Until the answer
 * arrives guarded actions stay hidden, so nobody sees a button that then fails.
 */
export function usePermissions(): (needs?: Needs) => boolean {
  const ws = useWorkspaces().current?.slug ?? "";
  const { data } = useQuery({
    queryKey: ["v2", ws, "me/permissions"],
    queryFn: () => sld<MyPermissions>(`/api/v2/workspaces/${pathKey(ws)}/me/permissions`),
    enabled: Boolean(ws),
    staleTime: 60_000,
  });
  return (needs) => holds(data, needs);
}
