"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, Input, Label } from "@sld/ui";
import { SldError } from "@/lib/sld";
import { useTranslations } from "@/lib/i18n-client";
import { DEFAULT_SETTING, termBody, validTerm } from "@/features/workspaces/lib/project-term";
import { TermPicker } from "@/features/workspaces/ui/term-picker";
import { useCreateWorkspace } from "../lib/api";
import { SLUG_PATTERN, slugFrom } from "../lib/slug";

/** Step 1: name → slug (editable); the new workspace becomes the active one. */
export function CreateWorkspaceForm() {
  const t = useTranslations("onboarding.workspace");
  const router = useRouter();
  const [name, setName] = useState("");
  const [slug, setSlug] = useState<string | null>(null);
  const [term, setTerm] = useState(DEFAULT_SETTING);
  const tt = useTranslations("projectTerm.onboarding");
  const create = useCreateWorkspace();
  const shownSlug = slug ?? slugFrom(name);
  const conflict = create.error instanceof SldError && create.error.status === 409;
  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    create.mutate(
      { name: name.trim(), slug: shownSlug, project_term: termBody(term) },
      { onSuccess: () => router.push("/onboarding/project") },
    );
  };
  return (
    <Card className="flex flex-col gap-4 p-6">
      <form className="flex flex-col gap-4" onSubmit={submit}>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="ws-name">{t("name")}</Label>
          <Input
            autoFocus
            id="ws-name"
            maxLength={80}
            onChange={(e) => setName(e.target.value)}
            placeholder={t("namePlaceholder")}
            required
            value={name}
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="ws-slug">{t("slug")}</Label>
          <Input
            aria-describedby="ws-slug-hint"
            id="ws-slug"
            maxLength={40}
            onChange={(e) => setSlug(e.target.value.toLowerCase())}
            pattern={SLUG_PATTERN}
            required
            value={shownSlug}
          />
          <p className="text-xs text-muted-foreground" id="ws-slug-hint">
            {t("slugHint", { slug: shownSlug || "…" })}
          </p>
        </div>
        <div className="flex flex-col gap-1.5">
          <p className="text-sm font-medium">{tt("legend")}</p>
          <TermPicker name="ws-term" onChange={setTerm} value={term} />
          <p className="text-xs text-muted-foreground">{tt("hint")}</p>
        </div>
        {create.isError ? (
          <p className="text-sm text-destructive" role="alert">
            {conflict ? t("taken") : t("failed")}
          </p>
        ) : null}
        <Button disabled={create.isPending || !name.trim() || !validTerm(term)} type="submit" variant="cta">
          {t("create")}
        </Button>
      </form>
    </Card>
  );
}
