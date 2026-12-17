"use client";

import { useQuery } from "@tanstack/react-query";

export type Setup = { needed: boolean; code_required: boolean };

/** Whether the install still needs its first administrator; undefined while asking. */
export const useSetup = () =>
  useQuery({
    queryKey: ["setup"],
    queryFn: async () => (await fetch("/api/auth/setup")).json() as Promise<Setup>,
    retry: false,
  }).data;
