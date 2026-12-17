"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { AmbientBackground, Button, Input } from "@sld/ui";
import { BrandArrow } from "@sld/ui/brand";
import { passwordSchema } from "@/features/admin/lib/forms";
import { KiboopSays } from "@/features/onboarding/ui/kiboop-says";
import { useSetup } from "@/features/onboarding/lib/use-setup";
import { LocaleSelect } from "@/features/shell/ui/locale-select";
import { Field } from "@/features/stacks/ui/field";
import { useLocaleControl, useTranslations } from "@/lib/i18n-client";

/** The API's rule for a username. */
const USERNAME = "[A-Za-z][A-Za-z0-9_\\-]{2,11}";
const ERRORS: Record<number, string> = { 403: "code", 409: "taken" };

/** First visit to a new install: its administrator, owner of everything. */
export default function SetupPage() {
  const t = useTranslations("setup");
  const language = useLocaleControl();
  const router = useRouter();
  const setup = useSetup();
  const [username, setUsername] = useState("admin");
  const [passwd, setPasswd] = useState("");
  const [confirm, setConfirm] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (setup && !setup.needed) router.replace("/auth/login");
  }, [setup, router]);
  if (!setup?.needed) return null;

  async function submit(event: FormEvent) {
    event.preventDefault();
    const checked = passwordSchema.safeParse({ passwd, confirm });
    if (!checked.success) return setError(checked.error.issues[0]?.message === "mismatch" ? "mismatch" : "weak");
    setBusy(true);
    setError(null);
    const answer = await fetch("/api/auth/setup", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ username, password: passwd, code }),
    }).catch(() => null);
    setBusy(false);
    if (!answer?.ok) return setError(ERRORS[answer?.status ?? 0] ?? "failed");
    router.replace(((await answer.json()) as { next: string }).next);
  }

  return (
    <AmbientBackground className="flex min-h-svh items-center justify-center bg-background p-6">
      <main className="mx-auto flex w-full max-w-md flex-col gap-6">
        <KiboopSays text={t("intro")} title={t("title")} />
        <form className="flex flex-col gap-4 rounded-2xl border border-border bg-card p-6" onSubmit={(event) => void submit(event)}>
          <Field help={t("usernameHelp")} id="username" label={t("username")}>
            <Input aria-describedby="username-help" autoComplete="username" id="username" onChange={(e) => setUsername(e.target.value)} pattern={USERNAME} required title={t("usernameHelp")} value={username} />
          </Field>
          <Field help={t("passwordHelp")} id="password" label={t("password")}>
            <Input aria-describedby="password-help" autoComplete="new-password" autoFocus id="password" onChange={(e) => setPasswd(e.target.value)} required type="password" value={passwd} />
          </Field>
          <Field id="confirm" label={t("confirm")}>
            <Input autoComplete="new-password" id="confirm" onChange={(e) => setConfirm(e.target.value)} required type="password" value={confirm} />
          </Field>
          {setup.code_required ? (
            <Field help={t("codeHelp")} id="code" label={t("code")}>
              <Input aria-describedby="code-help" autoComplete="off" id="code" onChange={(e) => setCode(e.target.value)} required type="password" value={code} />
            </Field>
          ) : null}
          {error ? <p className="text-sm text-destructive" role="alert">{t(`errors.${error}`)}</p> : null}
          <Button className="w-full" disabled={busy} type="submit" variant="cta">
            {t(busy ? "creating" : "submit")}
            <BrandArrow className="text-primary-foreground" size={15} />
          </Button>
          <LocaleSelect className="flex flex-col gap-1.5" onChange={language.choose} value={language.locale} />
        </form>
      </main>
    </AmbientBackground>
  );
}
