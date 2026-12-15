"use client";

import { X } from "lucide-react";
import { useEffect, useId, useRef, type ReactNode } from "react";
import styles from "./dialog.module.css";
import { IconButton } from "./icon-button";

export type DialogProps = {
  open: boolean;
  title: string;
  closeLabel: string;
  onClose: () => void;
  children: ReactNode;
  /** `wide` for side-by-side content such as comparisons; `side` for a details drawer. */
  size?: "default" | "wide" | "side";
  className?: string;
};

/** Modal on the native <dialog>: focus trap, Escape and inert background for free. */
export function Dialog(props: DialogProps) {
  const { open, title, closeLabel, onClose, children, size, className } = props;
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal?.();
    if (!open && dialog.open) dialog.close?.();
  }, [open]);

  return (
    <dialog
      ref={ref}
      className={[styles.dialog, size && styles[size], className].filter(Boolean).join(" ")}
      aria-labelledby={titleId}
      onClose={onClose}
    >
      <header className={styles.header}>
        <h2 id={titleId} className={styles.title}>
          {title}
        </h2>
        <IconButton label={closeLabel} icon={<X size={18} />} onClick={onClose} />
      </header>
      <div className={styles.body}>{children}</div>
    </dialog>
  );
}
