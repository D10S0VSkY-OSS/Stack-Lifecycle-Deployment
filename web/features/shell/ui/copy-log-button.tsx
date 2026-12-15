"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { useTranslations } from "@/lib/i18n-client";

/** Copies a whole log; says "Copied" for a moment. */
export function CopyLogButton({ text, className = "" }: { text: string; className?: string }) {
  const t = useTranslations("common");
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };
  return (
    <button
      className={`inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-xs focus-visible:outline-2 ${className}`}
      disabled={!text}
      onClick={() => void copy()}
      type="button"
    >
      {copied ? <Check aria-hidden size={13} /> : <Copy aria-hidden size={13} />}
      {copied ? t("copied") : t("copy")}
    </button>
  );
}
