"use client";

import { Button, Input, Label, Select } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { useId } from "react";
import { useTranslations } from "@/lib/i18n-client";

type Props = {
  open: boolean;
  title: string;
  confirm: string;
  initial?: string;
  /** Squads to create the board in; absent when renaming. */
  squads?: string[];
  pending: boolean;
  error: Error | null;
  onClose: () => void;
  onSubmit: (name: string, squad?: string) => void;
};

/** Asks for a dashboard name (create, rename and duplicate share it). */
export function NameDialog(props: Props) {
  const t = useTranslations("analytics.boards");
  const common = useTranslations("common");
  const nameId = useId();
  const squadId = useId();
  const submit = (form: FormData) => {
    const squad = String(form.get("squad") ?? "");
    props.onSubmit(String(form.get("name") ?? "").trim(), squad || undefined);
  };
  return (
    <Dialog
      open={props.open}
      title={props.title}
      closeLabel={common("close")}
      onClose={props.onClose}
    >
      <form action={submit} className="flex flex-col gap-3">
        <Label htmlFor={nameId}>{t("name")}</Label>
        <Input id={nameId} name="name" required maxLength={80} defaultValue={props.initial} />
        {props.squads && (
          <>
            <Label htmlFor={squadId}>{t("squad")}</Label>
            <Select id={squadId} name="squad" defaultValue="">
              <option value="">{t("squadDefault")}</option>
              {props.squads.map((squad) => (
                <option key={squad} value={squad}>
                  {squad}
                </option>
              ))}
            </Select>
          </>
        )}
        {props.error && (
          <p role="alert" className="text-sm text-destructive">
            {props.error.message}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" onClick={props.onClose}>
            {common("cancel")}
          </Button>
          <Button type="submit" disabled={props.pending}>
            {props.confirm}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
