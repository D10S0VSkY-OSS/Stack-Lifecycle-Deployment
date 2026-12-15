"use client";

import Link from "next/link";
import { useState } from "react";
import { useTranslations } from "@/lib/i18n-client";
import { DiscoveredStacks } from "@/features/stacks/ui/git-import/discovered-stacks";
import { RepoFinder } from "@/features/stacks/ui/git-import/repo-finder";

export default function ImportStacksPage() {
  const t = useTranslations("stacks");
  const [repo, setRepo] = useState<{ url: string; branch: string } | null>(null);
  return (
    <div className="flex flex-col gap-4">
      <Link className="text-sm text-muted-foreground hover:underline" href="/stacks">← {t("backToList")}</Link>
      <h1 className="text-xl font-bold text-foreground">{t("git.title")}</h1>
      <RepoFinder onPick={(url, branch) => setRepo({ url, branch })} />
      {repo ? <DiscoveredStacks branch={repo.branch} key={`${repo.url}@${repo.branch}`} repoUrl={repo.url} /> : null}
    </div>
  );
}
