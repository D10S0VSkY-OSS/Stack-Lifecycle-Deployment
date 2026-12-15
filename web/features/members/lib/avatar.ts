"use client";

import { isPathKey, pathKey } from "@/lib/path-id";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";

/** The signed-in person's SSO photo: the BFF (/api) forwards to the API's /api/v2. */
export const MY_AVATAR_SRC = "/api/api/v2/me/avatar";

/** A co-member's SSO photo by username, in the active workspace. */
export function memberAvatarSrc(ws: string, username: string): string | undefined {
  if (!isPathKey(ws) || !isPathKey(username)) return undefined;
  return `/api/api/v2/workspaces/${pathKey(ws)}/avatars/${pathKey(username)}`;
}

export function useMemberAvatar(): (username: string) => string | undefined {
  const ws = useWorkspaces().current?.slug ?? "";
  return (username) => memberAvatarSrc(ws, username);
}
