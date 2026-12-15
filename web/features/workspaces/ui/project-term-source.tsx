"use client";

import { MessageValuesProvider } from "@/lib/i18n-client";
import { useProjectTerm } from "../lib/use-project-term";

/** Every message below says the active workspace's word for a project. */
export function ProjectTermSource({ children }: { children: React.ReactNode }) {
  return <MessageValuesProvider values={useProjectTerm().values}>{children}</MessageValuesProvider>;
}
