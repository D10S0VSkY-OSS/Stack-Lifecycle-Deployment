"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Card, Input, Label } from "@sld/ui";
import { Tabs } from "@sld/ui/tabs";
import { useTranslations } from "@/lib/i18n-client";
import { groupSettings, settingsValues } from "../lib/forms";
import { platformApi } from "../lib/platform-api";
import type { SettingItem } from "../types";
import { FormError } from "./form-error";

const initialValues = (catalog: SettingItem[]) =>
  Object.fromEntries(catalog.map((i) => [i.key, i.secret ? "" : i.value]));

/** Platform settings by category; PUT sends only non-blank values, as the legacy form did. */
export function SettingsForm({ catalog }: { catalog: SettingItem[] }) {
  const t = useTranslations("admin.settings");
  const common = useTranslations("common");
  const qc = useQueryClient();
  const groups = groupSettings(catalog);
  const [values, setValues] = useState<Record<string, string>>(() => initialValues(catalog));
  const save = useMutation({
    mutationFn: () => platformApi.updateSettings(settingsValues(values)),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["settings"] }),
  });
  const field = (item: SettingItem) => (
    <SettingField item={item} key={item.key} onChange={(v) => setValues((s) => ({ ...s, [item.key]: v }))} value={values[item.key] ?? ""} />
  );
  return (
    <Card className="flex flex-col gap-4 p-5">
      <Tabs
        items={groups.map(([c, items]) => ({
          id: c,
          label: c.charAt(0).toUpperCase() + c.slice(1),
          content: <div className="grid gap-4 pt-3 sm:grid-cols-2">{items.map(field)}</div>,
        }))}
        label={t("categories")}
      />
      <div className="flex items-center gap-3">
        <Button disabled={save.isPending} onClick={() => save.mutate()}>
          {save.isPending ? common("saving") : common("save")}
        </Button>
        {save.isSuccess ? <span className="text-sm text-muted-foreground" role="status">{t("saved")}</span> : null}
      </div>
      <FormError error={save.error} />
    </Card>
  );
}

function SettingField({ item, value, onChange }: { item: SettingItem; value: string; onChange: (v: string) => void }) {
  const t = useTranslations("admin.settings");
  const id = `cfg-${item.key}`;
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{item.label}</Label>
      <Input
        autoComplete={item.secret ? "new-password" : "off"}
        id={id}
        onChange={(e) => onChange(e.target.value)}
        placeholder={item.secret ? (item.has_value ? t("secretSet") : t("secretUnset")) : undefined}
        type={item.secret ? "password" : "text"}
        value={value}
      />
      <code className="text-xs text-muted-foreground">{item.key}</code>
    </div>
  );
}
