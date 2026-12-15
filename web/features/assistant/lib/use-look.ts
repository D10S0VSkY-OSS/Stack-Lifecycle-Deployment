"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { useAssistantApi } from "../api";
import type { Look } from "../contracts";
import { DEFAULT_AVATAR } from "./kiboop-avatars";

export const DEFAULT_LOOK: Look = { avatar: DEFAULT_AVATAR };
const lookKey = ["assistant-look"] as const;

/** The person's mascot look; the default until it loads or if the API fails. */
export function useLook(): Look {
  const { getLook, ready } = useAssistantApi();
  const { data } = useQuery({
    queryKey: lookKey,
    queryFn: () => getLook().catch(() => DEFAULT_LOOK),
    enabled: ready,
    staleTime: Infinity,
  });
  return data ?? DEFAULT_LOOK;
}

/** Saves a new look and shows it at once; on failure the saved one comes back. */
export function useChangeLook() {
  const client = useQueryClient();
  const { updateLook } = useAssistantApi();
  return useMutation({
    mutationFn: updateLook,
    onMutate: (look: Look) => {
      const previous = client.getQueryData<Look>(lookKey);
      client.setQueryData(lookKey, look);
      return { previous };
    },
    onError: (_error, _look, context) => client.setQueryData(lookKey, context?.previous),
    onSuccess: (saved) => client.setQueryData(lookKey, saved),
  });
}

/**
 * A look tried on before saving: shown at once wherever the mascot is, through the same
 * cache entry, and put back as it was unless `commit` saves it. Unmounting puts it back.
 */
export function useLookPreview() {
  const client = useQueryClient();
  const { updateLook } = useAssistantApi();
  const before = useRef<Look | null>(null);
  const restore = () => {
    if (before.current) client.setQueryData(lookKey, before.current);
    before.current = null;
  };
  // On unmount only: closing the drawer by any way puts the saved look back.
  useEffect(() => restore, []);
  return {
    changed: () => before.current !== null,
    preview: (look: Look) => {
      before.current ??= client.getQueryData<Look>(lookKey) ?? DEFAULT_LOOK;
      client.setQueryData(lookKey, look);
    },
    restore,
    /** Saves the look on screen; a failure keeps the draft on screen to try again. */
    commit: async () => {
      const look = client.getQueryData<Look>(lookKey);
      if (!before.current || !look) return;
      client.setQueryData(lookKey, await updateLook(look));
      before.current = null;
    },
  };
}
