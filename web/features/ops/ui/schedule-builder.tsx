"use client";

import { useState } from "react";
import { Input, Label, Select } from "@sld/ui";
import { SegmentedControl } from "@sld/ui/segmented";
import { useTranslations, useIntlTag } from "@/lib/i18n-client";
import { isValidCron } from "../lib/cron";
import { nextRuns } from "../lib/cron-next";
import { clock, cronOf, EVERY_HOURS, parseClock, presetOf, type Preset, type PresetKind } from "../lib/cron-presets";
import { exactLabel, whenLabel } from "../lib/when";
import { TimezoneField } from "./timezone-field";

const MODES: PresetKind[] = ["weekdays", "daily", "weekly", "hours", "advanced"];
const WEEKDAYS = [1, 2, 3, 4, 5, 6, 0];

/** The preset a mode starts from, keeping the time already chosen. */
function presetFor(kind: Preset["kind"], from: Preset | null): Preset {
  const hour = from && "hour" in from ? from.hour : 8;
  const minute = from?.minute ?? 0;
  const starts: Record<Preset["kind"], Preset> = {
    weekdays: { kind: "weekdays", hour, minute },
    daily: { kind: "daily", hour, minute },
    weekly: { kind: "weekly", weekday: 1, hour, minute },
    hours: { kind: "hours", every: 6, minute },
  };
  return starts[kind];
}

export type ScheduleWhen = { cron: string; timezone: string };

/** Presets or a raw cron, with a description in words and the next three runs. */
export function ScheduleBuilder({ value, onChange }: { value: ScheduleWhen; onChange: (v: ScheduleWhen) => void }) {
  const t = useTranslations("ops.schedules");
  const preset = presetOf(value.cron);
  const [mode, setMode] = useState<PresetKind>(preset?.kind ?? "advanced");
  const setPreset = (p: Preset) => onChange({ ...value, cron: cronOf(p) });
  const pick = (id: string) => {
    setMode(id as PresetKind);
    if (id !== "advanced") setPreset(presetFor(id as Preset["kind"], preset));
  };
  return (
    <fieldset className="m-0 flex min-w-0 flex-col gap-3 border-0 p-0">
      <legend className="sld-label mb-1.5">{t("when")}</legend>
      <SegmentedControl
        label={t("mode")}
        onChange={pick}
        options={MODES.map((id) => ({ id, label: t(`modes.${id}`) }))}
        value={mode}
      />
      <div className="grid gap-3 sm:grid-cols-2">
        {mode === "advanced" || !preset ? (
          <CronField cron={value.cron} onChange={(cron) => onChange({ ...value, cron })} />
        ) : (
          <PresetFields preset={preset} onChange={setPreset} />
        )}
        <TimezoneField onChange={(timezone) => onChange({ ...value, timezone })} value={value.timezone} />
      </div>
      <Preview value={value} />
    </fieldset>
  );
}

function CronField({ cron, onChange }: { cron: string; onChange: (cron: string) => void }) {
  const t = useTranslations("ops");
  const invalid = Boolean(cron) && !isValidCron(cron);
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor="s-cron">{t("schedules.cron")}</Label>
      <Input aria-invalid={invalid} className="font-mono" id="s-cron" onChange={(e) => onChange(e.target.value)} value={cron} />
      {invalid ? <span className="text-xs text-destructive">{t("cron.invalid")}</span> : null}
    </div>
  );
}

function PresetFields({ preset, onChange }: { preset: Preset; onChange: (p: Preset) => void }) {
  const t = useTranslations("ops.schedules");
  if (preset.kind === "hours") {
    return (
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="s-every">{t("every")}</Label>
        <Select id="s-every" onChange={(e) => onChange({ ...preset, every: Number(e.target.value) })} value={preset.every}>
          {EVERY_HOURS.map((n) => <option key={n} value={n}>{t("everyHours", { count: n })}</option>)}
        </Select>
        <span className="text-xs text-muted-foreground">{t("minimumHint")}</span>
      </div>
    );
  }
  return (
    <div className="flex gap-3">
      {preset.kind === "weekly" ? (
        <div className="flex flex-1 flex-col gap-1.5">
          <Label htmlFor="s-day">{t("weekday")}</Label>
          <Select id="s-day" onChange={(e) => onChange({ ...preset, weekday: Number(e.target.value) })} value={preset.weekday}>
            {WEEKDAYS.map((d) => <option key={d} value={d}>{t(`days.${d}`)}</option>)}
          </Select>
        </div>
      ) : null}
      <div className="flex flex-1 flex-col gap-1.5">
        <Label htmlFor="s-at">{t("at")}</Label>
        <Input id="s-at" onChange={(e) => onChange({ ...preset, ...parseClock(e.target.value) })}
          type="time" value={clock(preset.hour, preset.minute)} />
      </div>
    </div>
  );
}

/** "De lunes a viernes a las 06:00 (Europe/Madrid)" and the next three runs. */
export function useDescribe() {
  const t = useTranslations("ops.schedules");
  return ({ cron, timezone }: ScheduleWhen) => {
    const p = presetOf(cron);
    const time = p && "hour" in p ? clock(p.hour, p.minute) : "";
    const values = p ? { ...p, time, day: "weekday" in p ? t(`days.${p.weekday}`) : "" } : { cron };
    return t("describe.zone", { text: t(`describe.${p?.kind ?? "custom"}`, values), zone: timezone });
  };
}

function Preview({ value }: { value: ScheduleWhen }) {
  const t = useTranslations("ops.schedules");
  const describe = useDescribe();
  const runs = nextRuns(value.cron, value.timezone);
  const tag = useIntlTag();
  return (
    <div className="rounded-md border border-border bg-muted/40 p-3 text-sm" aria-live="polite">
      <p className="font-medium text-foreground">{describe(value)}</p>
      <p className="mt-2 text-xs text-muted-foreground">{t("preview")}</p>
      {runs?.length ? (
        <ul className="mt-1 flex flex-col gap-0.5">
          {runs.map((at) => {
            const iso = new Date(at).toISOString();
            return <li key={at} title={exactLabel(iso, tag)}>{whenLabel(iso, Date.now(), tag)}</li>;
          })}
        </ul>
      ) : (
        <p className="mt-1 text-muted-foreground">{t("noPreview")}</p>
      )}
    </div>
  );
}
