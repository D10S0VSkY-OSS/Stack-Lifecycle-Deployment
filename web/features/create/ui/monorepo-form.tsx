"use client";

import { Button, Input } from "@sld/ui";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { FormField } from "@/features/deployments/ui/form-field";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { createApi } from "../lib/api";
import styles from "./pipeline.module.css";

/** Where new stacks are saved: chosen once per workspace by whoever manages it. */
export function MonorepoForm({
  current,
  onDone,
}: {
  current?: string | null;
  onDone?: () => void;
}) {
  const t = useTranslations("create");
  const ws = useWorkspaces().current?.slug ?? "";
  const can = usePermissions();
  const queries = useQueryClient();
  const [url, setUrl] = useState(current ?? "");
  const save = useMutation({
    mutationFn: () => createApi(ws).chooseMonorepo(url.trim()),
    onSuccess: async () => {
      await queries.invalidateQueries({ queryKey: ["v2", ws, "stack-monorepo"] });
      onDone?.();
    },
  });
  if (!can({ permission: "workspace:manage", workspace: true })) {
    return <p className={styles.note}>{t("repo.askAdmin")}</p>;
  }
  return (
    <form
      className={styles.actions}
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate();
      }}
    >
      <FormField
        className="min-w-64 flex-1"
        error={save.error?.message}
        id="monorepo-url"
        label={t("repo.label")}
      >
        <Input
          id="monorepo-url"
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://gitlab.com/equipo/stacks.git"
          value={url}
        />
      </FormField>
      <Button disabled={!url.trim() || save.isPending} type="submit">
        {t("repo.save")}
      </Button>
      <p className={styles.note}>
        {t("repo.hint")}{" "}
        <Link className="underline" href="/integrations">
          {t("repo.integrations")}
        </Link>
      </p>
    </form>
  );
}
