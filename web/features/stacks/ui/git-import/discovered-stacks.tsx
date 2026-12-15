"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Button, Card } from "@sld/ui";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { gitImportApi, registerPayload, rowsFromTree, type ImportRow } from "../../lib/git-import";
import { stacksApi } from "../../lib/stacks-v2";
import { ImportRowsTable, type RowStatus } from "./import-rows";

/** Step 2: folders with IaC in one repo; the selected ones are registered one by one. */
export function DiscoveredStacks({ repoUrl, branch }: { repoUrl: string; branch: string }) {
  const t = useTranslations("stacks.git");
  const qc = useQueryClient();
  const ws = useWorkspaces().current?.slug ?? "";
  const tree = useQuery({
    queryKey: ["git-tree", ws, repoUrl, branch],
    queryFn: () => gitImportApi(ws).tree(repoUrl, branch),
    enabled: Boolean(ws),
  });
  const [rows, setRows] = useState<ImportRow[]>([]);
  const [status, setStatus] = useState<Record<string, RowStatus>>({});
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    setRows(tree.data ? rowsFromTree(tree.data) : []);
    setStatus({});
  }, [tree.data]);

  const register = async () => {
    setBusy(true);
    for (const row of rows.filter((r) => r.selected)) {
      try {
        await stacksApi(ws).create(registerPayload(row, repoUrl, branch));
        setStatus((s) => ({ ...s, [row.path]: { ok: true } }));
        setRows((rs) => rs.map((r) => (r.path === row.path ? { ...r, selected: false } : r)));
      } catch (err) {
        setStatus((s) => ({ ...s, [row.path]: { ok: false, detail: String(err) } }));
      }
    }
    setBusy(false);
    void qc.invalidateQueries({ queryKey: ["stacks"] });
  };

  const results = Object.values(status);
  return (
    <Card className="flex flex-col gap-3 p-5">
      <h2 className="text-sm font-semibold">{t("stacksIn", { repo: `${repoUrl} @ ${branch}` })}</h2>
      {tree.isLoading ? <p className="text-sm text-muted-foreground">{t("discovering")}</p> : null}
      {tree.error ? <p className="text-sm text-destructive" role="alert">{String(tree.error)}</p> : null}
      {tree.data && !rows.length ? <p className="text-sm text-muted-foreground">{t("noStacks")}</p> : null}
      {rows.length ? <ImportRowsTable rows={rows} setRows={setRows} status={status} /> : null}
      <div className="flex items-center gap-3">
        <Button disabled={busy || !rows.some((r) => r.selected)} onClick={() => void register()}>{t("registerSelected")}</Button>
        <span aria-live="polite" className="text-sm text-muted-foreground">
          {results.length ? t("summary", { ok: results.filter((r) => r.ok).length, fail: results.filter((r) => !r.ok).length }) : ""}
        </span>
      </div>
    </Card>
  );
}
