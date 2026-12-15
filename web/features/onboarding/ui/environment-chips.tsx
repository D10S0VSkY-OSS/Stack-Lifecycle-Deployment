"use client";

import { useState } from "react";
import { X } from "lucide-react";
import { Badge, Button, Input } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { slugFrom } from "../lib/slug";

export const DEFAULT_ENVIRONMENTS = ["dev", "stage", "prod"];

/** Environment names as removable chips plus a field to add one. */
export function EnvironmentChips(props: { values: string[]; onChange: (values: string[]) => void }) {
  const t = useTranslations("onboarding.project");
  const [draft, setDraft] = useState("");
  const add = () => {
    const slug = slugFrom(draft);
    if (slug && !props.values.includes(slug)) props.onChange([...props.values, slug]);
    setDraft("");
  };
  return (
    <div className="flex flex-col gap-2">
      <ul className="flex list-none flex-wrap gap-2 p-0" aria-label={t("environments")}>
        {props.values.map((env) => (
          <li key={env}>
            <Badge className="gap-1" variant="secondary">
              {env}
              <button
                aria-label={t("removeEnvironment", { name: env })}
                className="rounded focus-visible:outline-2"
                onClick={() => props.onChange(props.values.filter((v) => v !== env))}
                type="button"
              >
                <X aria-hidden size={12} />
              </button>
            </Badge>
          </li>
        ))}
      </ul>
      <div className="flex gap-2">
        <Input
          aria-label={t("addEnvironment")}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => (e.key === "Enter" ? (e.preventDefault(), add()) : undefined)}
          value={draft}
        />
        <Button onClick={add} type="button" variant="outline">
          {t("addEnvironment")}
        </Button>
      </div>
    </div>
  );
}
