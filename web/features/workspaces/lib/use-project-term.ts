"use client";

import { useLocale } from "@/lib/i18n-client";
import { projectTerm, type ProjectTerm } from "./project-term";
import { useWorkspaces } from "./use-workspaces";

/** The active workspace's term in the UI language (the default preset while it loads). */
export function useProjectTerm(): ProjectTerm {
  return projectTerm(useWorkspaces().current?.project_term, useLocale());
}
