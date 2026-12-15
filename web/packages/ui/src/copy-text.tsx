"use client";

import { Check, Copy } from "lucide-react";
import { useState, type ReactNode } from "react";

/** A value people paste elsewhere (ids, ARNs, URLs, outputs): shown as it is, with a
 *  small copy button beside it that confirms with a check for a moment. */
export function CopyText({
  value,
  label,
  copiedLabel,
  children,
}: {
  value: string;
  label: string;
  copiedLabel: string;
  children?: ReactNode;
}) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    await navigator.clipboard.writeText(value);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };
  return (
    <span className="sld-copy">
      {children ?? <span className="sld-copy-value">{value}</span>}
      <button
        aria-label={copied ? copiedLabel : label}
        className="sld-copy-button"
        onClick={() => void copy()}
        title={copied ? copiedLabel : label}
        type="button"
      >
        {copied ? <Check aria-hidden size={13} /> : <Copy aria-hidden size={13} />}
      </button>
      <span aria-live="polite" className="sr-only">{copied ? copiedLabel : ""}</span>
    </span>
  );
}
