"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Card, Input, Label } from "@sld/ui";
import { platformApi } from "../lib/platform-api";
import { useTranslations } from "@/lib/i18n-client";
import { passwordSchema } from "../lib/forms";
import { FormError } from "./form-error";

/** Changes the signed-in user's password; the current one is required (PUT /api/v2/me/password). */
export function PasswordCard() {
  const t = useTranslations("admin.account");
  const [current, setCurrent] = useState("");
  const [passwd, setPasswd] = useState("");
  const [confirm, setConfirm] = useState("");
  const [issues, setIssues] = useState<string[]>([]);
  const reset = useMutation({
    mutationFn: () => platformApi.changeMyPassword(current, passwd),
    onSuccess: () => {
      setCurrent("");
      setPasswd("");
      setConfirm("");
    },
  });
  const submit = () => {
    const parsed = passwordSchema.safeParse({ passwd, confirm });
    setIssues(parsed.success ? [] : parsed.error.issues.map((i) => t(`errors.${i.message}`)));
    if (parsed.success) reset.mutate();
  };
  return (
    <Card className="flex flex-col gap-3 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">{t("password")}</h2>
      <div className="grid gap-3 sm:grid-cols-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="a-current">{t("currentPassword")}</Label>
          <Input autoComplete="current-password" id="a-current" onChange={(e) => setCurrent(e.target.value)} type="password" value={current} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="a-pass">{t("newPassword")}</Label>
          <Input aria-describedby="a-pass-rules" autoComplete="new-password" id="a-pass" onChange={(e) => setPasswd(e.target.value)} type="password" value={passwd} />
          <span className="text-xs text-muted-foreground" id="a-pass-rules">{t("passwordRules")}</span>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="a-confirm">{t("confirmPassword")}</Label>
          <Input autoComplete="new-password" id="a-confirm" onChange={(e) => setConfirm(e.target.value)} type="password" value={confirm} />
        </div>
      </div>
      <div className="flex items-center gap-3">
        <Button disabled={!current || !passwd || reset.isPending} onClick={submit}>{t("changePassword")}</Button>
        {reset.isSuccess ? <span className="text-sm text-muted-foreground" role="status">{t("passwordChanged")}</span> : null}
      </div>
      {issues.length ? <ul className="text-sm text-destructive" role="alert">{issues.map((i) => <li key={i}>{i}</li>)}</ul> : null}
      <FormError error={reset.error} />
    </Card>
  );
}
