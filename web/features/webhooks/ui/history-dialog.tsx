"use client";

import { useState, type ReactNode } from "react";
import { Badge, Button } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { LoadMore } from "@/features/shell/ui/load-more";
import { useInfiniteList } from "@/lib/use-infinite-list";
import { exactLabel, whenLabel } from "@/features/ops/lib/when";
import { useIntlTag, useTranslations } from "@/lib/i18n-client";
import { useChange, useWebhooksApi } from "../lib/use-webhooks";
import type { Call, Delivery, Webhook } from "../lib/webhooks-v2";

type Variant = "secondary" | "destructive" | "success" | "outline";
const VARIANT: Record<Delivery["status"] | Call["status"], Variant> = {
  pending: "secondary", delivered: "success", failed: "destructive",
  running: "secondary", accepted: "success", ignored: "outline", refused: "destructive",
}; // prettier-ignore

interface Entry {
  id: string;
  status: keyof typeof VARIANT;
  title: string;
  detail: string | null;
  at: string;
}

/** A button that opens the entries, newest first, read again while the drawer is open. */
function HistoryDialog<T>(props: { name: string; queryKey: string[]; path: string; entry: (row: T) => Entry; action?: (e: Entry) => ReactNode }) {
  const t = useTranslations("webhooks");
  const common = useTranslations("common");
  const tag = useIntlTag();
  const [open, setOpen] = useState(false);
  const { items, error, isLoading, hasMore, loadMore } = useInfiniteList(props.queryKey, props.path, props.entry, { enabled: open, pageSize: 20, refetchInterval: 5_000 });
  return (
    <>
      <Button onClick={() => setOpen(true)} size="sm" variant="outline">{t("history")}</Button>
      <Dialog closeLabel={common("close")} onClose={() => setOpen(false)} open={open} size="side" title={t("historyOf", { name: props.name })}>
        {error ? <p className="text-sm text-destructive" role="alert">{error.message}</p> : null}
        {!items.length && !isLoading && !error ? <p className="text-sm text-muted-foreground">{t("noHistory")}</p> : null}
        <ul className="m-0 flex list-none flex-col gap-3 p-0 text-left">
          {items.map((e) => (
            <li className="flex flex-col gap-1 border-b border-border pb-3 text-sm" key={e.id}>
              <span className="flex items-center justify-between gap-2">
                <Badge variant={VARIANT[e.status]}>{t(`status.${e.status}`)}</Badge>
                <span className="text-xs text-muted-foreground" title={exactLabel(e.at, tag)}>{whenLabel(e.at, Date.now(), tag)}</span>
              </span>
              <span className="break-all font-mono text-xs">{e.title}</span>
              {e.detail ? <span className="text-xs text-muted-foreground">{e.detail}</span> : null}
              {props.action?.(e)}
            </li>
          ))}
        </ul>
        <LoadMore hasMore={hasMore} loadMore={loadMore} />
      </Dialog>
    </>
  );
}

export function DeliveryHistory({ hook }: { hook: Webhook }) {
  const t = useTranslations("webhooks");
  const { ws, api, canWrite } = useWebhooksApi();
  const queryKey = ["webhook-deliveries", ws, hook.id];
  const again = useChange("webhook-deliveries", (id: string) => api.redeliver(hook.id, id));
  const entry = (d: Delivery): Entry => ({
    id: d.id, status: d.status, title: d.event, at: d.created_at,
    detail: [d.attempts ? t("attempts", { count: d.attempts }) : "", d.error ?? ""].filter(Boolean).join(" · "),
  }); // prettier-ignore
  return (
    <HistoryDialog
      action={(e) => canWrite && e.status !== "pending" ? (
        <Button className="self-start" disabled={again.isPending} onClick={() => again.mutate(e.id)} size="sm" variant="ghost">{t("sendAgain")}</Button>
      ) : null}
      entry={entry}
      name={hook.name}
      path={ws ? api.deliveriesPath(hook.id) : ""}
      queryKey={queryKey}
    />
  );
}

export function CallHistory({ id, name }: { id: string; name: string }) {
  const t = useTranslations("webhooks");
  const { ws, api } = useWebhooksApi();
  const reason = (c: Call) =>
    c.detail === "PING" ? t("ignoredPing") : c.detail === "OTHER_BRANCH" ? t("ignoredBranch") : c.detail;
  const entry = (c: Call): Entry => ({
    id: c.id, status: c.status, title: c.ref ?? "—", at: c.created_at, detail: reason(c),
  }); // prettier-ignore
  return <HistoryDialog entry={entry} name={name} path={ws ? api.callsPath(id) : ""} queryKey={["webhook-calls", ws, id]} />;
}
