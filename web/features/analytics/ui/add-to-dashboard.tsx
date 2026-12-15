"use client";

import { Button } from "@sld/ui";
import Link from "next/link";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useTranslations } from "@/lib/i18n-client";
import type { ChartSpec, ChartTable } from "../contracts";
import { boardHref, useAddProposedChart } from "./use-board";

type Props = { spec: ChartSpec; table: ChartTable; className?: string };

/** One click puts a chart the assistant drew on the dashboard on screen (or a writable one). */
export function AddToDashboard({ spec, table, className }: Props) {
  const t = useTranslations("assistant.tools");
  const add = useAddProposedChart();
  if (!usePermissions()({ permission: "dashboards:write" })) return null;
  return (
    <div className={className}>
      {add.isSuccess ? (
        <Link className="text-primary underline" href={boardHref(add.data?.id)}>
          {t("addedToDashboard")}
        </Link>
      ) : (
        <Button size="small" onClick={() => add.mutate({ spec, table })} disabled={add.isPending}>
          {t("addToDashboard")}
        </Button>
      )}
      {add.isError && <p role="alert">{t("addFailed")}</p>}
    </div>
  );
}
