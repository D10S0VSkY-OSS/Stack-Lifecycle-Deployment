"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { Button, Card } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { GoogleLogo, MicrosoftLogo } from "@sld/ui/provider-logos";
import { SldError } from "@/lib/sld";
import { useTranslations } from "@/lib/i18n-client";
import { linkAction, ssoLinksApi, type LinkedIdentity } from "../lib/sso-links";

type Provider = { name: string; label: string };

const KEYS = ["me", "sso-identities"] as const;
const LOGOS: Record<string, typeof GoogleLogo> = { google: GoogleLogo, entra: MicrosoftLogo };
const OUTCOMES = new Set(["done", "taken", "error"]);

/** External accounts the user signs in with: link one (form POST to the BFF) or unlink. */
export function LinkedAccountsCard() {
  const t = useTranslations("admin.linkedAccounts");
  const names = useTranslations("auth");
  const outcome = useSearchParams().get("link") ?? "";
  const { data: providers = [] } = useQuery({
    queryKey: ["auth", "providers"],
    queryFn: async () => (await (await fetch("/api/auth/providers")).json()) as Provider[],
    staleTime: Infinity,
  });
  const { data: linked = [] } = useQuery({ queryKey: KEYS, queryFn: ssoLinksApi.list });
  if (providers.length === 0 && linked.length === 0) return null;
  return (
    <Card className="flex flex-col gap-3 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">{t("title")}</h2>
      {OUTCOMES.has(outcome) ? (
        <p className={outcome === "done" ? "text-sm text-muted-foreground" : "text-sm text-destructive"} role="status">
          {t(`outcome.${outcome}`)}
        </p>
      ) : null}
      <LinkedList linked={linked} />
      <div className="flex flex-wrap gap-2">
        {providers.map(({ name }) => {
          const Logo = LOGOS[name];
          return (
            <form action={linkAction(name)} key={name} method="post">
              <Button type="submit" variant="outline">
                {Logo ? <Logo size={18} /> : null}
                {t("link", { provider: names(`providers.${name}`) })}
              </Button>
            </form>
          );
        })}
      </div>
    </Card>
  );
}

function LinkedList({ linked }: { linked: LinkedIdentity[] }) {
  const t = useTranslations("admin.linkedAccounts");
  const names = useTranslations("auth");
  const common = useTranslations("common");
  const qc = useQueryClient();
  const [unlinking, setUnlinking] = useState<LinkedIdentity | null>(null);
  const unlink = useMutation({
    mutationFn: (link: LinkedIdentity) => ssoLinksApi.unlink(link.id),
    onSettled: () => setUnlinking(null),
    onSuccess: () => void qc.invalidateQueries({ queryKey: KEYS }),
  });
  if (!linked.length) return <p className="text-sm text-muted-foreground">{t("empty")}</p>;
  const lastMethod = unlink.error instanceof SldError && unlink.error.status === 409;
  return (
    <>
      <ul className="flex flex-col gap-1 text-sm">
        {linked.map((link) => (
          <li className="flex items-center gap-3" key={link.id}>
            <span className="font-medium">{names(`providers.${link.provider}`)}</span>
            <span className="text-muted-foreground">{link.email}</span>
            <Button onClick={() => setUnlinking(link)} size="sm" variant="ghost">{t("unlink")}</Button>
          </li>
        ))}
      </ul>
      {unlink.error ? (
        <p className="text-sm text-destructive" role="alert">
          {lastMethod ? t("lastMethod") : unlink.error.message}
        </p>
      ) : null}
      <ConfirmDialog
        cancelLabel={common("cancel")}
        confirmLabel={t("unlink")}
        onCancel={() => setUnlinking(null)}
        onConfirm={() => unlinking && unlink.mutate(unlinking)}
        open={Boolean(unlinking)}
        pending={unlink.isPending}
        title={t("unlinkTitle", { email: unlinking?.email })}
      >
        {t("unlinkBody")}
      </ConfirmDialog>
    </>
  );
}
