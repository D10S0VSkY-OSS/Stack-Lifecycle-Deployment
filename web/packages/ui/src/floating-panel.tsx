"use client";

import { X } from "lucide-react";
import {
  useEffect,
  useId,
  useRef,
  type CSSProperties,
  type HTMLAttributes,
  type ReactNode,
  type RefObject,
} from "react";
import styles from "./floating-panel.module.css";
import { IconButton } from "./icon-button";

export type FloatingPanelProps = {
  id?: string;
  open: boolean;
  title: string;
  closeLabel: string;
  onClose: () => void;
  /** Distance from the bottom-right corner of the window, like the launcher it belongs to. */
  anchor: { right: number; bottom: number };
  /** Fixed size (e.g. one the person chose); defaults to the stylesheet's. */
  size?: { width: number; height: number };
  className?: string;
  style?: CSSProperties;
  /** Pointer handlers that make the title bar a drag handle. */
  dragHandle?: HTMLAttributes<HTMLElement>;
  /** A resize control, drawn in the top-left corner. */
  resizer?: ReactNode;
  /** Drawn before the title (e.g. the launcher itself, which the panel replaces). */
  leading?: ReactNode;
  /** Fills the window: no anchor, size, drag or resize. */
  maximized?: boolean;
  /** Extra buttons in the title bar, before the close button. */
  actions?: ReactNode;
  children: ReactNode;
};

/** Focus the panel when it opens; Escape inside it closes it. */
function useEscape(open: boolean, ref: RefObject<HTMLElement | null>, onClose: () => void) {
  const close = useRef(onClose);

  // Latest handler without re-running the effect below (which would steal the focus).
  useEffect(() => {
    close.current = onClose;
  });

  useEffect(() => {
    if (!open) return;
    ref.current?.focus();
    // Escape from anywhere inside the panel (a dialog role, so no handler on the element).
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || !ref.current?.contains(document.activeElement)) return;
      event.stopPropagation();
      close.current();
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, ref]);
}

/**
 * Non-modal panel next to a floating launcher (support-chat style): the page stays usable,
 * Escape closes it and the caller gets focus back. Stays mounted while hidden so its
 * content (a conversation) is kept.
 */
export function FloatingPanel(props: FloatingPanelProps) {
  const { id, open, title, closeLabel, onClose, anchor, size, maximized, children } = props;
  const dragHandle = maximized ? undefined : props.dragHandle;
  const resizer = maximized ? undefined : props.resizer;
  const place = maximized ? {} : { right: anchor.right, bottom: anchor.bottom, ...size };
  const ref = useRef<HTMLElement>(null);
  const titleId = useId();
  useEscape(open, ref, onClose);

  return (
    <section
      id={id}
      ref={ref}
      role="dialog"
      aria-modal="false"
      aria-labelledby={titleId}
      tabIndex={-1}
      hidden={!open}
      className={[styles.panel, props.className].filter(Boolean).join(" ")}
      style={{ ...props.style, ...place }}
      data-resizable={resizer ? "" : undefined}
      data-maximized={maximized ? "" : undefined}
    >
      {resizer}
      <header
        className={styles.header}
        data-draggable={dragHandle ? "" : undefined}
        {...dragHandle}
      >
        {props.leading}
        <h2 id={titleId} className={styles.title}>
          {title}
        </h2>
        {props.actions}
        <IconButton label={closeLabel} icon={<X size={18} />} onClick={onClose} />
      </header>
      <div className={styles.body}>{children}</div>
    </section>
  );
}
