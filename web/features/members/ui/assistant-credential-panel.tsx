"use client";

import { useState } from "react";
import { Button, Input, Label } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { useQuery } from "@tanstack/react-query";
import { sld } from "@/lib/sld";
import { useTranslations } from "@/lib/i18n-client";
import { useWorkspaceWrite, wsPath } from "../lib/api";

type Credential = { key_id: string; rotated_at: string };
type Rotated = Credential & { credential: string };
const PATH = "/assistant-credential";

/** The workspace's assistant key: its id, and the owner's rotation (secret shown once). */
export function AssistantCredentialPanel({ ws }: { ws: string }) {
  const t = useTranslations("members.assistant");
  const tc = useTranslations("common");
  const current = useQuery({
    queryKey: ["v2", ws, PATH],
    queryFn: () => sld<Credential>(wsPath(ws, PATH)),
  });
  const write = useWorkspaceWrite<Rotated>(ws);
  const [confirming, setConfirming] = useState(false);
  const rotate = () => write.mutate({ method: "POST", path: `${PATH}/rotations` });
  return (
    <div className="flex max-w-xl flex-col gap-3">
      <p className="text-sm text-muted-foreground">{t("intro")}</p>
      {current.data ? (
        <p className="text-sm">{t("current", { key: current.data.key_id, date: current.data.rotated_at })}</p>
      ) : null}
      {write.data ? (
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="assistant-credential-secret">{t("once")}</Label>
          <Input id="assistant-credential-secret" readOnly value={write.data.credential} />
        </div>
      ) : null}
      {write.isError ? <p className="text-sm text-destructive" role="alert">{t("failed")}</p> : null}
      <div>
        <Button disabled={write.isPending} onClick={() => setConfirming(true)} variant="outline">
          {t("rotate")}
        </Button>
      </div>
      <ConfirmDialog
        cancelLabel={tc("cancel")}
        confirmLabel={t("rotate")}
        onCancel={() => setConfirming(false)}
        onConfirm={() => {
          setConfirming(false);
          rotate();
        }}
        open={confirming}
        pending={write.isPending}
        title={t("rotate")}
      >
        {t("confirm")}
      </ConfirmDialog>
    </div>
  );
}
