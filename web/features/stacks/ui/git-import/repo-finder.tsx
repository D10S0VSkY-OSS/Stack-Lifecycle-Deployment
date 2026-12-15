"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Card, Input, Label, Select } from "@sld/ui";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { GIT_PROVIDERS, gitImportApi, gitlabIntegrations, type GitProvider } from "../../lib/git-import";
import { useIntegrations } from "@/features/admin/lib/use-integrations";
import { DirectRepo, RepoList } from "./repo-list";

export type PickRepo = (repoUrl: string, branch: string) => void;

/** Step 1: list the repos of a GitHub or GitLab namespace, or take one URL directly. */
export function RepoFinder({ onPick }: { onPick: PickRepo }) {
  const t = useTranslations("stacks.git");
  const ws = useWorkspaces().current?.slug ?? "";
  const gitlab = gitlabIntegrations(useIntegrations().data);
  const [provider, setProvider] = useState<GitProvider>("github");
  const [host, setHost] = useState("");
  const [namespace, setNamespace] = useState("");
  const [pattern, setPattern] = useState("");
  const list = useMutation({ mutationFn: () => gitImportApi(ws).repos(provider, host, namespace, pattern) });
  return (
    <Card className="flex flex-col gap-3 p-5">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="g-provider">{t("provider")}</Label>
          <Select id="g-provider" onChange={(e) => setProvider(e.target.value as GitProvider)} value={provider}>
            {GIT_PROVIDERS.map((p) => <option key={p} value={p}>{t(`providers.${p}`)}</option>)}
          </Select>
        </div>
        {provider === "gitlab" ? (
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="g-host">{t("integration")}</Label>
            <Select id="g-host" onChange={(e) => setHost(e.target.value)} value={host}>
              <option value="">gitlab.com</option>
              {gitlab.map((i) => <option key={i.id} value={i.base_url ?? ""}>{i.name} · {i.base_url}</option>)}
            </Select>
          </div>
        ) : null}
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="g-namespace">{t("namespace")}</Label>
          <Input id="g-namespace" onChange={(e) => setNamespace(e.target.value)} value={namespace} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="g-pattern">{t("pattern")}</Label>
          <Input id="g-pattern" onChange={(e) => setPattern(e.target.value)} placeholder={t("patternExample")} value={pattern} />
        </div>
        {/* Not filled while it cannot run: a disabled primary reads as broken. */}
        <Button
          aria-describedby={namespace.trim() ? undefined : "g-list-hint"}
          className="self-end"
          disabled={list.isPending || !namespace.trim()}
          onClick={() => list.mutate()}
          variant={namespace.trim() ? "default" : "outline"}
        >
          {list.isPending ? t("listing") : t("listRepos")}
        </Button>
      </div>
      {namespace.trim() ? null : <p className="text-xs text-muted-foreground" id="g-list-hint">{t("listHint")}</p>}
      {list.error ? <p className="text-sm text-destructive" role="alert">{String(list.error)}</p> : null}
      {list.data ? <RepoList listing={list.data} onPick={onPick} /> : null}
      <DirectRepo onPick={onPick} />
    </Card>
  );
}
