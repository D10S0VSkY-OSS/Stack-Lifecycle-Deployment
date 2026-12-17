"use client";

import { useQuery } from "@tanstack/react-query";
import { projectSlugs } from "./project-slugs";

/** Project id → slug of workspace `ws`; undefined while it loads. */
export const useProjectSlugs = (ws: string) =>
  useQuery({ queryKey: ["project-slugs", ws], queryFn: () => projectSlugs(ws), enabled: Boolean(ws) }).data;
