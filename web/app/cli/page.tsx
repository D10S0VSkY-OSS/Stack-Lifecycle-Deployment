"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useId, useState, type FormEvent } from "react";
import { Button, Input, Label } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { OnboardingFrame } from "@/features/onboarding/ui/onboarding-frame";
import { sld } from "@/lib/sld";
import { useIntlTag, useTranslations } from "@/lib/i18n-client";

type Pending = { requested_from: string; created_at: string };
const BASE = "/api/v2/cli/logins";

/** `cs login` ends here: the signed-in person types the code their terminal shows, sees
 *  where the request came from and decides. Opening a link approves nothing. */
export default function CliLoginPage() {
  const t = useTranslations("cliLogin");
  // Never taken from the link: the person types what their own terminal shows.
  const [code, setCode] = useState("");
  const [typed, setTyped] = useState("");
  const inputId = useId();
  const pending = useQuery({
    queryKey: ["cli-login", code],
    queryFn: () => sld<Pending>(`${BASE}/pending?${new URLSearchParams({ user_code: code })}`),
    enabled: code.length >= 8,
    retry: false,
  });
  const decide = useMutation({
    mutationFn: (approve: boolean) =>
      sld(`${BASE}/decision`, { method: "POST", body: JSON.stringify({ user_code: code, approve }) }),
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    setCode(typed.trim());
  };
  const intro = decide.isSuccess
    ? t(decide.variables ? "approved" : "denied")
    : pending.isError || decide.isError ? t("failed") : t("intro");
  return (
    <OnboardingFrame intro={intro} step={1} title={t("title")}>
      {!code || pending.isError ? (
        <form className="flex flex-col gap-3" onSubmit={submit}>
          <Label htmlFor={inputId}>{t("enter")}</Label>
          <Input autoComplete="off" className="font-mono" id={inputId} onChange={(e) => setTyped(e.target.value)} value={typed} />
          <Button type="submit">{t("check")}</Button>
        </form>
      ) : pending.data && !decide.isSuccess ? (
        <RequestCard code={code} decide={decide.mutate} pending={pending.data} working={decide.isPending} />
      ) : !decide.isSuccess && !decide.isError ? (
        <div className="flex justify-center"><BrandSpinner size={32} /></div>
      ) : null}
    </OnboardingFrame>
  );
}

function RequestCard(props: { code: string; pending: Pending; working: boolean; decide: (approve: boolean) => void }) {
  const t = useTranslations("cliLogin");
  const tag = useIntlTag();
  const { code, pending, working, decide } = props;
  return (
    <div className="flex flex-col gap-4">
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
        <dt className="text-muted-foreground">{t("code")}</dt>
        <dd className="font-mono text-lg tracking-widest">{code.toUpperCase()}</dd>
        <dt className="text-muted-foreground">{t("from")}</dt>
        <dd>{pending.requested_from} · {new Date(pending.created_at).toLocaleTimeString(tag)}</dd>
      </dl>
      <p className="text-sm text-muted-foreground">{t("warning")}</p>
      <div className="flex gap-3">
        <Button disabled={working} onClick={() => decide(true)}>{t("approve")}</Button>
        <Button disabled={working} onClick={() => decide(false)} variant="ghost">{t("deny")}</Button>
      </div>
    </div>
  );
}
