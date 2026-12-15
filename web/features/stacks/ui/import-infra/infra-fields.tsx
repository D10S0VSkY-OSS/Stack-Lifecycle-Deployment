"use client";

import { Input, Label } from "@sld/ui";
import { PlaceFields } from "@/features/deployments/ui/place-fields";
import { useTranslations } from "@/lib/i18n-client";
import type { ImportInfraForm } from "../../lib/import-infra";

type Set = <K extends keyof ImportInfraForm>(key: K, value: ImportInfraForm[K]) => void;
type TextKey = "name" | "branch" | "project_path" | "tfvar_file" | "tf_version";
const TEXT: [TextKey, string][] = [
  ["name", "name"],
  ["branch", "branch"],
  ["project_path", "projectPath"],
  ["tfvar_file", "tfvarFile"],
  ["tf_version", "tfVersion"],
];

/** Deployment fields of the import: where and with which inputs it runs. */
export function InfraFields({ form, set }: { form: ImportInfraForm; set: Set }) {
  const t = useTranslations("stacks.importInfra");
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {TEXT.map(([key, label]) => (
        <div className="flex flex-col gap-1.5" key={key}>
          <Label htmlFor={`i-${key}`}>{t(label)}</Label>
          <Input id={`i-${key}`} onChange={(e) => set(key, e.target.value)} value={form[key]} />
        </div>
      ))}
      <PlaceFields environment={form.environment} errors={{}} onChange={set} squad={form.squad} />
    </div>
  );
}
