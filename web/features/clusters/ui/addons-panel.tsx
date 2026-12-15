"use client";

import { useState } from "react";
import { Badge, Button, Card } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { Addon } from "../lib/api";
import { useClusterRead, useClustersApi } from "../lib/use-clusters";
import { ResourceTable } from "./resource-table";

type Capability = { key: string; installed: boolean; kinds: string[] };

/** One row per capability: installed when any of its implementations is. */
export function capabilitiesOf(addons: Addon[]): Capability[] {
  const byKey = new Map<string, Capability>();
  for (const addon of addons) {
    const seen = byKey.get(addon.capability) ?? { key: addon.capability, installed: false, kinds: [] };
    seen.installed ||= addon.installed;
    if (addon.installed) seen.kinds = [...new Set([...seen.kinds, ...addon.kinds])];
    byKey.set(addon.capability, seen);
  }
  return [...byKey.values()];
}

/** What the cluster runs, by capability; the installed ones open their objects. */
export function AddonsPanel({ clusterId, namespace }: { clusterId: string; namespace?: string }) {
  const t = useTranslations("clusters");
  const api = useClustersApi();
  const { data, error } = useClusterRead(clusterId, ["addons"], () => api.addons(clusterId));
  const [open, setOpen] = useState<string | null>(null);
  const shown = capabilitiesOf(data ?? []).find((c) => c.key === open);
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-muted-foreground">{t("addons.intro")}</p>
      {error ? <p className="text-sm text-destructive" role="alert">{error.message}</p> : null}
      <ul className="grid list-none gap-3 p-0 sm:grid-cols-2 lg:grid-cols-3">
        {capabilitiesOf(data ?? []).map((c) => (
          <li key={c.key}>
            <Card className="flex items-center justify-between gap-2 p-3">
              <span className="text-sm font-medium">{t(`addons.capabilities.${c.key}`)}</span>
              <span className="flex items-center gap-2">
                <Badge variant={c.installed ? "default" : "secondary"}>
                  {c.installed ? t("addons.installed") : t("addons.missing")}
                </Badge>
                {c.installed && c.kinds.length ? (
                  <Button aria-pressed={open === c.key} onClick={() => setOpen(open === c.key ? null : c.key)} size="sm" variant="outline">
                    {t("addons.browse")}
                  </Button>
                ) : null}
              </span>
            </Card>
          </li>
        ))}
      </ul>
      {shown?.kinds.map((kind) => <ResourceTable clusterId={clusterId} key={kind} kind={kind} namespace={namespace} />)}
    </div>
  );
}
