"use client";

import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { AmbientBackground, Button, Input, Label } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { BrandArrow, BrandMark } from "@sld/ui/brand";
import { SetupGate } from "@/features/onboarding/ui/setup-gate";
import { SsoButtons } from "@/features/onboarding/ui/sso-buttons";
import { LocaleSelect } from "@/features/shell/ui/locale-select";
import { useLocaleControl, useTranslations } from "@/lib/i18n-client";

const ERRORS: Record<number, string> = { 429: "throttled" };

function LoginForm() {
  const t = useTranslations("auth");
  const language = useLocaleControl();
  const router = useRouter();
  const search = useSearchParams();
  const returnTo = search.get("returnTo") ?? "/";
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(search.get("error") === "sso" ? "sso" : null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ username, password, returnTo }),
    });
    setBusy(false);
    if (!res.ok) return setError(ERRORS[res.status] ?? "invalid");
    // The BFF already checked the path: only this host, never another origin.
    router.replace(((await res.json()) as { next: string }).next);
  }

  return (
    <AmbientBackground className="flex min-h-svh items-center justify-center bg-background p-6">
      <form
        className="mx-auto w-full max-w-sm rounded-2xl border border-border bg-card p-8"
        onSubmit={(event) => void submit(event)}
      >
        <div className="sld-mark-ink mb-6 flex flex-col items-center gap-3 text-center">
          {busy ? <BrandSpinner size={40} /> : <BrandMark size={40} />}
          <div>
            <h1 className="text-lg font-bold text-foreground">{t("title")}</h1>
            <p className="text-sm text-muted-foreground">{t("subtitle")}</p>
          </div>
        </div>
        <SsoButtons returnTo={returnTo} />
        <div className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="username">{t("username")}</Label>
            <Input
              autoComplete="username"
              id="username"
              onChange={(e) => setUsername(e.target.value)}
              required
              value={username}
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="password">{t("password")}</Label>
            <Input
              autoComplete="current-password"
              id="password"
              onChange={(e) => setPassword(e.target.value)}
              required
              type="password"
              value={password}
            />
          </div>
          {error ? (
            <p className="text-sm text-destructive" role="alert">
              {t(`errors.${error}`)}
            </p>
          ) : null}
          <Button className="mt-2 w-full" disabled={busy} type="submit" variant="cta">
            {t("submit")}
            <BrandArrow className="text-primary-foreground" size={15} />
          </Button>
          <LocaleSelect
            className="mt-2 flex flex-col gap-1.5"
            onChange={language.choose}
            value={language.locale}
          />
        </div>
      </form>
    </AmbientBackground>
  );
}

/** useSearchParams needs a Suspense boundary when the page is prerendered. */
export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <SetupGate />
      <LoginForm />
    </Suspense>
  );
}
