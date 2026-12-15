"use client";

import { Dialog } from "@sld/ui/dialog";
import { useTranslations } from "@/lib/i18n-client";
import { useChangeLook, useLook } from "../lib/use-look";
import { AvatarPicker } from "./avatar-picker";

/** Lets the person pick their Kiboop; saved on the server for them alone. */
export function LookPanel() {
  const t = useTranslations("assistant.look");
  const look = useLook();
  const change = useChangeLook();
  return (
    <div>
      <AvatarPicker onChange={(next) => change.mutate(next)} value={look} />
      {change.isError && <p role="alert">{t("error")}</p>}
    </div>
  );
}

/** The look picker in a dialog, opened from the palette button in the chat's title bar. */
export function LookDialog({ onClose }: { onClose: () => void }) {
  const t = useTranslations("assistant.look");
  const common = useTranslations("common");
  return (
    <Dialog open title={t("title")} closeLabel={common("close")} onClose={onClose}>
      <LookPanel />
    </Dialog>
  );
}
