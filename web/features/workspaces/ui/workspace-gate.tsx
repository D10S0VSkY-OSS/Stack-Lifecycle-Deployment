"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useWorkspaces } from "../lib/use-workspaces";

/** Someone with no workspace yet has nothing to see here: onboarding first. */
export function WorkspaceGate() {
  const router = useRouter();
  const { isSuccess, workspaces } = useWorkspaces();
  useEffect(() => {
    if (isSuccess && workspaces.length === 0) router.replace("/onboarding");
  }, [isSuccess, workspaces.length, router]);
  return null;
}
