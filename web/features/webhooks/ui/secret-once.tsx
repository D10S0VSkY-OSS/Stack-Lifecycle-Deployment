"use client";

import { CopyText } from "@sld/ui/copy-text";
import { useTranslations } from "@/lib/i18n-client";

/** The values to paste in the other system, right after creating: the secret is not shown again. */
export function SecretOnce({ secret, address }: { secret: string; address?: string }) {
  const t = useTranslations("webhooks");
  const common = useTranslations("common");
  const rows = [...(address ? [[t("address"), address]] : []), [t("secret"), secret]];
  return (
    <div className="flex flex-col gap-2 rounded-md border border-terminal-accent/40 [&_.sld-copy-button]:text-terminal-text! [&_.sld-copy-button]:opacity-100! bg-surface-terminal p-3 text-xs" role="status">
      {rows.map(([label, value]) => (
        <div className="flex flex-col gap-0.5" key={label}>
          <span className="text-terminal-text opacity-70">{label}</span>
          <CopyText copiedLabel={common("copied")} label={common("copy")} value={value}>
            <span className="break-all font-mono text-terminal-text">{value}</span>
          </CopyText>
        </div>
      ))}
      <span className="text-terminal-text">{t("secretOnce")}</span>
    </div>
  );
}
