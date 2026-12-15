"use client";

import { useState } from "react";
import { Button } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { Dialog } from "@sld/ui/dialog";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { useCloudAccounts, useCloudProviders, type ProviderKey } from "../lib/api";
import { AccountItem } from "./account-item";
import { ConnectForm } from "./connect-form";

/** Proveedores: the accounts of one cloud in the active workspace, and a new one. */
export function AccountsPanel({ provider }: { provider: ProviderKey }) {
  const t = useTranslations("cloudAccounts");
  const tc = useTranslations("common");
  const ws = useWorkspaces().current?.slug;
  const card = useCloudProviders(ws).data?.find((c) => c.key === provider);
  const { data, isLoading } = useCloudAccounts(ws);
  const [open, setOpen] = useState(false);
  if (isLoading) return <BrandSpinner size={32} />;
  const accounts = (data ?? []).filter((a) => a.provider === provider);
  const name = t(`providers.${provider}`);
  return (
    <div className="flex flex-col gap-3">
      <Button className="self-start" disabled={!card} onClick={() => setOpen(true)} variant="cta">
        {t("connectTo", { name })}
      </Button>
      {accounts.length ? (
        accounts.map((account) => <AccountItem account={account} card={card} key={account.id} ws={ws} />)
      ) : (
        <p className="text-sm text-muted-foreground">{t("empty", { name })}</p>
      )}
      <Dialog closeLabel={tc("close")} onClose={() => setOpen(false)} open={open} title={t("connectTo", { name })}>
        {card ? <ConnectForm card={card} onDone={() => setOpen(false)} ws={ws} /> : null}
      </Dialog>
    </div>
  );
}
