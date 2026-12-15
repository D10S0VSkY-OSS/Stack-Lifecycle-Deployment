"use client";

import { useQuery } from "@tanstack/react-query";

export type Me = {
  username: string;
  fullname: string;
  email?: string;
  /** The language I picked (null: none); effective: mine, else the browser's, else es. */
  locale?: string | null;
  effective_locale?: string;
};

/** The signed-in person, through the BFF (`/api/auth/me`). */
export function useMe() {
  return useQuery({
    queryKey: ["me"],
    queryFn: async () => {
      const response = await fetch("/api/auth/me");
      if (!response.ok) throw new Error(`me ${response.status}`);
      return (await response.json()) as Me;
    },
    staleTime: 5 * 60_000,
  });
}
