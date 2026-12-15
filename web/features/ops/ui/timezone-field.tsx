"use client";

import { useMemo } from "react";
import { Input, Label } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";

/** The browser's own zone: the default of a new schedule. */
export const browserZone = () => Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";

const zones = () => ["UTC", ...Intl.supportedValuesOf("timeZone").filter((z) => z !== "UTC")];

/** IANA zone, typed with suggestions (native datalist: searchable and accessible). */
export function TimezoneField({ value, onChange }: { value: string; onChange: (zone: string) => void }) {
  const t = useTranslations("ops.schedules");
  const all = useMemo(zones, []);
  const unknown = Boolean(value) && !all.includes(value);
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor="s-tz">{t("timezone")}</Label>
      <Input aria-invalid={unknown} autoComplete="off" id="s-tz" list="s-tz-list"
        onChange={(e) => onChange(e.target.value)} placeholder={t("timezonePlaceholder")} value={value} />
      <datalist id="s-tz-list">
        {all.map((zone) => <option key={zone} value={zone} />)}
      </datalist>
      {unknown ? <span className="text-xs text-destructive">{t("timezoneUnknown")}</span> : null}
    </div>
  );
}
