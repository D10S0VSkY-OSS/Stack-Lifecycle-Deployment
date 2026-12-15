"use client";

import Link from "next/link";
import { Badge, Card } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { useDeployLog, useTask } from "@/features/deploy-logs/lib/use-deploy-log";
import { useTranslations } from "@/lib/i18n-client";

/** One task's state, exit code and output (live while it runs). */
export function TaskOutput({ id }: { id: string }) {
  const t = useTranslations("records.tasks");
  const task = useTask(id);
  const { state, running, log } = useDeployLog(id);
  if (task.isLoading) return <div className="flex h-64 items-center justify-center"><BrandSpinner size={40} /></div>;
  if (!task.data) return <p className="text-muted-foreground">{t("notFound")}</p>;
  const module = task.data.result.module;
  return (
    <div className="flex flex-col gap-4">
      <Link className="text-sm text-primary no-underline hover:underline" href="/tasks">← {t("back")}</Link>
      <h1 className="break-all font-mono text-lg font-bold text-foreground">{t("title", { id })}</h1>
      <Card className="flex flex-wrap items-center gap-x-8 gap-y-2 p-4 text-sm">
        <span>{t("state")} <Badge variant={state === "SUCCESS" ? "default" : running ? "secondary" : "destructive"}>{state ?? "—"}</Badge></span>
        {module?.rc !== undefined ? <span>{t("rc")}: <span className="font-mono">{module.rc}</span></span> : null}
        {module?.command ? <span>{t("command")}: <span className="font-mono">{module.command}</span></span> : null}
        {running ? <BrandSpinner size={18} /> : null}
      </Card>
      <section aria-label={t("output")}>
        <pre className="max-h-[640px] overflow-auto rounded-xl bg-surface-terminal p-4 font-mono text-xs leading-relaxed text-terminal-text">
          {log || t("empty")}
        </pre>
      </section>
    </div>
  );
}
