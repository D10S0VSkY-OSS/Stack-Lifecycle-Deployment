"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { useSetup } from "../lib/use-setup";

/** A new install has nobody to sign in as: create the administrator first. */
export function SetupGate() {
  const router = useRouter();
  const needed = useSetup()?.needed;
  useEffect(() => {
    if (needed) router.replace("/auth/setup");
  }, [needed, router]);
  return null;
}
