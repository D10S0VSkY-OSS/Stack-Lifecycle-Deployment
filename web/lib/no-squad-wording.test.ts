import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { de } from "@/messages/de";
import { en } from "@/messages/en";
import { es } from "@/messages/es";
import { fr } from "@/messages/fr";
import { pt } from "@/messages/pt";

/** Messages that may say squad / proyecto, each with its reason. */
const ALLOWED_KEYS = new Set([
  "projectTerm.presets.squad.singular", // the "squad" preset itself
  "projectTerm.presets.squad.plural",
  "projectTerm.presets.squad.example",
  "projectTerm.presets.project.singular", // the default preset itself
  "projectTerm.presets.project.plural",
  "workflows.importHint", // the export file's own field name
  "workflowList.dropHint",
  "ops.providers.emptyGcp", // a Google Cloud project, not ours
  "webhooks.fields.project", // a Google Cloud project, not ours
  "projectTerm.settings.intro", // says the API keeps saying "projects"
  "stacks.fields.project_path", // a folder in the repository, an IaC field name
  "stacks.info.path",
  "stacks.importInfra.projectPath",
  "deploys.fields.project_path",
  "landing.capabilities.finops.body", // public landing: no workspace term before sign-in
]);

function leaves(node: unknown, path: string[] = []): [string, string][] {
  if (typeof node === "string") return [[path.join("."), node]];
  if (typeof node !== "object" || node === null) return [];
  return Object.entries(node).flatMap(([key, value]) => leaves(value, [...path, key]));
}

/** Placeholders (`{term}`, `{gender, select, …}`) are not wording. */
const wording = (text: string) => text.replace(/\{[^{}]*\}/g, "").replace(/\{[^{}]*\}/g, "");

describe("no hard-coded project wording", () => {
  it.each(Object.entries({ es, en, fr, de, pt }))(
    "%s messages say the workspace's term, never squad or project",
    (_, messages) => {
      const entity = /squad|proyecto|project|projet|projekt|projeto/i;
      const offending = leaves(messages)
        .filter(([key, text]) => !ALLOWED_KEYS.has(key) && entity.test(wording(text)))
        .map(([key]) => key);
      expect(offending).toEqual([]);
    },
  );

  it("components show no literal Squad or Proyecto", () => {
    const files = ["app", "features"].flatMap((dir) => sources(join(__dirname, "..", dir)));
    // A quoted label, or JSX text, that names the entity outright.
    const quoted = /["'`]\s*(Squads?|Proyectos?)\b/;
    const jsxText = />[^<>{}=;()]*\b(squads?|proyectos?)\b[^<>{}]*</i;
    const offending = files.filter((file) => {
      const source = readFileSync(file, "utf8");
      return quoted.test(source) || jsxText.test(source);
    });
    expect(offending).toEqual([]);
  });
});

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sources(path);
    return /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : [];
  });
}
