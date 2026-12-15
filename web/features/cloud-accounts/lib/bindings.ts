import type { Binding, BindingIn } from "./api";

export const ALL_PROJECTS = "*all";
export type Row = { project: string; environment: string };

export const toBindings = (rows: Row[]): BindingIn[] =>
  rows
    .filter((r) => r.project)
    .map((r) => ({
      ...(r.project === ALL_PROJECTS ? { all_projects: true } : { project: r.project }),
      ...(r.environment ? { environment: r.environment } : {}),
    }));

/** Bindings as the editor shows them; a v1 squad "*" binding has no project to pick. */
export const toRows = (bindings: Binding[]): Row[] =>
  bindings
    .filter((b) => b.all_projects || b.project_id)
    .map((b) => ({
      project: b.all_projects ? ALL_PROJECTS : (b.project_id ?? ""),
      environment: b.environment_id ?? "",
    }));
