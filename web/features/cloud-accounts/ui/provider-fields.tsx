"use client";

import { Input, Label, Switch, Textarea } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { ProviderCard } from "../lib/api";

type Values<T> = Record<string, T>;
/** Pasted as several lines: a service-account JSON key, an SSH private key. */
const multiline = (name: string) => name.endsWith("_json") || name === "private_key";

/** Public references (role, subscription, tenant…); `use_*` settings are switches. */
export function SettingFields({ card, prefix, values, onChange }: {
  card: ProviderCard;
  prefix: string;
  values: Values<string | boolean>;
  onChange: (values: Values<string | boolean>) => void;
}) {
  const t = useTranslations("cloudAccounts");
  const showExternalId = card.external_id && values.role_arn;
  return (
    <>
      {card.settings.map((name) =>
        name.startsWith("use_") ? (
          <label className="flex items-center gap-2 text-sm" key={name}>
            <Switch
              checked={Boolean(values[name])}
              onCheckedChange={(on) => onChange({ ...values, [name]: on })}
            />
            <span>{t(`fields.${name}`)}</span>
          </label>
        ) : name === "ca_cert" ? (
          <div className="flex flex-col gap-1.5" key={name}>
            <Label htmlFor={`${prefix}-${name}`}>{t(`fields.${name}`)}</Label>
            <Textarea
              code
              id={`${prefix}-${name}`}
              onChange={(e) => onChange({ ...values, [name]: e.target.value })}
              rows={4}
              value={String(values[name] ?? "")}
            />
          </div>
        ) : (
          <div className="flex flex-col gap-1.5" key={name}>
            <Label htmlFor={`${prefix}-${name}`}>{t(`fields.${name}`)}</Label>
            <Input
              id={`${prefix}-${name}`}
              onChange={(e) => onChange({ ...values, [name]: e.target.value })}
              value={String(values[name] ?? "")}
            />
          </div>
        ),
      )}
      {showExternalId ? (
        <p className="text-xs text-muted-foreground">
          {t("externalId", { externalId: card.external_id ?? "" })}
        </p>
      ) : null}
    </>
  );
}

/** Write-only: what is typed here is sent once and never shown again. `hints` are the
 *  masked values already stored (editing): a blank field keeps its value. */
export function CredentialFields({ card, prefix, values, onChange, hints }: {
  card: ProviderCard;
  prefix: string;
  values: Values<string>;
  onChange: (values: Values<string>) => void;
  hints?: Values<string>;
}) {
  const t = useTranslations("cloudAccounts");
  return (
    <>
      {card.credentials.map((name) => {
        const id = `${prefix}-${name}`;
        const set = (value: string) => onChange({ ...values, [name]: value });
        return (
          <div className="flex flex-col gap-1.5" key={name}>
            <Label htmlFor={id}>{t(`fields.${name}`)}</Label>
            {multiline(name) ? (
              <Textarea
                code
                id={id}
                onChange={(e) => set(e.target.value)}
                placeholder={hints ? t("edit.keep") : undefined}
                rows={4}
                value={values[name] ?? ""}
              />
            ) : (
              <Input
                autoComplete="off"
                id={id}
                onChange={(e) => set(e.target.value)}
                placeholder={hints ? (hints[name] ?? t("edit.keep")) : undefined}
                type={name.endsWith("_id") ? "text" : "password"}
                value={values[name] ?? ""}
              />
            )}
          </div>
        );
      })}
    </>
  );
}
