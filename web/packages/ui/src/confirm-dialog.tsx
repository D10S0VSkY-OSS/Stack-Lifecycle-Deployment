"use client";

import { useId, useState, type ReactNode } from "react";
import { Dialog } from "./dialog";
import { Button, Input } from "./index";

export type ConfirmDialogProps = {
  open: boolean;
  title: string;
  /** What will happen and whether it can be undone. */
  children: ReactNode;
  confirmLabel: string;
  cancelLabel: string;
  pending?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
  /** Ask to type this exact text (e.g. the resource's name) before confirming. */
  typeToConfirm?: { text: string; label: string };
};

function TypedCheck({ text, label, onChange }: { text: string; label: string; onChange: (ok: boolean) => void }) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <label className="sld-label" htmlFor={id}>{label}</label>
      <Input autoComplete="off" autoFocus id={id} onChange={(e) => onChange(e.target.value === text)} spellCheck={false} />
    </div>
  );
}

/** Confirmation step for destructive actions (delete, destroy, revoke). */
export function ConfirmDialog(props: ConfirmDialogProps) {
  const { open, title, children, confirmLabel, cancelLabel, pending, typeToConfirm } = props;
  const [typed, setTyped] = useState(false);
  const blocked = Boolean(typeToConfirm) && !typed;
  return (
    <Dialog closeLabel={cancelLabel} onClose={() => { setTyped(false); props.onCancel(); }} open={open} title={title}>
      <div className="flex flex-col gap-4 text-sm">
        <div>{children}</div>
        {open && typeToConfirm ? <TypedCheck {...typeToConfirm} key={typeToConfirm.text} onChange={setTyped} /> : null}
        <div className="flex justify-end gap-2">
          <Button onClick={props.onCancel} variant="ghost">
            {cancelLabel}
          </Button>
          <Button disabled={pending || blocked} onClick={props.onConfirm} variant="destructive">
            {confirmLabel}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
