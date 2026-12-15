"use client";

import { useState } from "react";
import { Button, Input, Label } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { GitRepoListing } from "../../types";
import type { PickRepo } from "./repo-finder";

export function RepoList({ listing, onPick }: { listing: GitRepoListing; onPick: PickRepo }) {
  const t = useTranslations("stacks.git");
  return (
    <section>
      <h2 className="mb-2 text-sm font-semibold">
        {t("repos", { count: listing.repos.length })} · {listing.has_token ? t("token") : t("noToken")}
      </h2>
      {listing.repos.length ? (
        <ul className="m-0 flex list-none flex-col gap-1 p-0">
          {listing.repos.map((r) => (
            <li key={r.repo_url}>
              <Button className="w-full justify-between text-left" onClick={() => onPick(r.repo_url, r.default_branch)} variant="ghost">
                <span><strong>{r.name}</strong> <span className="text-xs text-muted-foreground">{r.path}</span></span>
                <span className="text-xs">{r.default_branch} →</span>
              </Button>
            </li>
          ))}
        </ul>
      ) : <p className="text-sm text-muted-foreground">{t("noRepos")}</p>}
    </section>
  );
}

export function DirectRepo({ onPick }: { onPick: PickRepo }) {
  const t = useTranslations("stacks.git");
  const [url, setUrl] = useState("");
  const [branch, setBranch] = useState("main");
  return (
    <div className="grid gap-3 sm:grid-cols-[1fr_10rem_auto]">
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="g-url">{t("directUrl")}</Label>
        <Input id="g-url" onChange={(e) => setUrl(e.target.value)} placeholder={t("urlExample")} value={url} />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="g-branch">{t("branch")}</Label>
        <Input id="g-branch" onChange={(e) => setBranch(e.target.value)} value={branch} />
      </div>
      <Button
        aria-describedby={url.trim() ? undefined : "g-discover-hint"}
        className="self-end"
        disabled={!url.trim()}
        onClick={() => onPick(url.trim(), branch.trim() || "main")}
        variant="outline"
      >
        {t("discover")}
      </Button>
      {url.trim() ? null : <p className="text-xs text-muted-foreground sm:col-span-3" id="g-discover-hint">{t("discoverHint")}</p>}
    </div>
  );
}
