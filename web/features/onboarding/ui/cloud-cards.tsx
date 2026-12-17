"use client";

import { useState } from "react";
import { Button, Card } from "@sld/ui";
import { CloudProviderIcon } from "@sld/ui/brand";
import { Dialog } from "@sld/ui/dialog";
import { useCloudAccounts, useCloudProviders, type Account, type ProviderKey } from "@/features/cloud-accounts/lib/api";
import { AccountStatus } from "@/features/cloud-accounts/ui/account-status";
import { ConnectForm } from "@/features/cloud-accounts/ui/connect-form";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";

export const KINDS: readonly ProviderKey[] = ["aws", "azure", "gcp", "custom", "ssh", "kubernetes"];

function CloudCard({ kind, accounts, onConnect }: {
  kind: ProviderKey;
  accounts: Account[];
  onConnect: () => void;
}) {
  const t = useTranslations("onboarding.cloud");
  const name = t(`cards.${kind}.name`);
  return (
    <Card className="flex flex-col gap-3 p-5">
      <div className="flex items-center gap-4">
        <CloudProviderIcon name={name} provider={kind} size={28} />
        <div className="min-w-0 flex-1">
          <h2 className="truncate font-semibold text-foreground">{name}</h2>
          <p className="truncate text-sm text-muted-foreground">
            {accounts.length ? t("connected", { count: accounts.length }) : t(`cards.${kind}.subtitle`)}
          </p>
        </div>
        <Button aria-label={t("connectTo", { name })} onClick={onConnect} variant="ghost">
          {t("connect")}
        </Button>
      </div>
      {accounts.map((a) => (
        <div className="flex items-center justify-between gap-2 text-sm" key={a.id}>
          <span className="truncate">{a.name}</span>
          <AccountStatus account={a} />
        </div>
      ))}
    </Card>
  );
}

/** Step 3: one card per cloud; "Conectar" opens the account form, bindings to the
 * project made in step 2 included. Accounts can be skipped. */
export function CloudCards({ ready, onDone }: { ready: boolean; onDone: () => void }) {
  const t = useTranslations("onboarding.cloud");
  const tc = useTranslations("common");
  const steps = useTranslations("firstSteps");
  const ws = useWorkspaces().current?.slug;
  const cards = useCloudProviders(ws).data ?? [];
  const accounts = useCloudAccounts(ws).data ?? [];
  const [open, setOpen] = useState<ProviderKey | null>(null);
  const card = cards.find((c) => c.key === open);
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2">
        {KINDS.map((kind) => (
          <CloudCard
            accounts={accounts.filter((a) => a.provider === kind)}
            key={kind}
            kind={kind}
            onConnect={() => setOpen(kind)}
          />
        ))}
      </div>
      <div className="flex justify-center">
        <Button className="min-w-40" onClick={onDone} variant={ready ? "cta" : "ghost"}>
          {ready ? steps("next") : steps("cloud.skip")}
        </Button>
      </div>
      <Dialog
        closeLabel={tc("close")}
        onClose={() => setOpen(null)}
        open={open !== null}
        title={open ? t("connectTo", { name: t(`cards.${open}.name`) }) : ""}
      >
        {card ? <ConnectForm card={card} onDone={() => setOpen(null)} ws={ws} /> : null}
      </Dialog>
    </>
  );
}
