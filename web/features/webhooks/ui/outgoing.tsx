"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Badge, Button, Card, DataTable, Input, Label, Select, Switch, Textarea } from "@sld/ui";
import { DeleteAction } from "@/features/ops/ui/delete-action";
import { useTranslations } from "@/lib/i18n-client";
import { useChange, useWebhooksApi, WEBHOOKS_KEY } from "../lib/use-webhooks";
import {
  destinationOf, FIELDS, KIND_NAMES, KINDS, MECHANISMS, TOPICS, validTemplate,
  type DestinationKind, type Field, type Topic, type Webhook,
} from "../lib/webhooks-v2"; // prettier-ignore
import { DeliveryHistory } from "./history-dialog";
import { SecretOnce } from "./secret-once";

const TEMPLATE_EXAMPLE = '{"text": "{{deployment.name}}: {{event}}"}';
type Values = Record<string, string>;

function DestinationField({ field, value, onChange }: { field: Field; value: string; onChange: (value: string) => void }) {
  const t = useTranslations("webhooks");
  const id = `w-${field.key}`;
  if (field.type === "check") {
    return (
      <label className="flex items-center gap-2 self-end pb-2 text-sm">
        <input checked={value !== "no"} onChange={(e) => onChange(e.target.checked ? "" : "no")} type="checkbox" />
        {t(`fields.${field.key}`)}
      </label>
    );
  }
  const label = t(`fields.${field.key}`);
  const shared = { id, value, placeholder: field.example, autoComplete: "off" };
  const long = field.type === "long" || field.type === "headers";
  return (
    <div className={long ? "flex flex-col gap-1.5 sm:col-span-2" : "flex flex-col gap-1.5"}>
      <Label htmlFor={id}>{field.optional ? t("optional", { label }) : label}</Label>
      {field.type === "mechanism" ? (
        <Select id={id} onChange={(e) => onChange(e.target.value)} value={value || MECHANISMS[0]}>
          {MECHANISMS.map((m) => <option key={m} value={m}>{m}</option>)}
        </Select>
      ) : long ? (
        <Textarea {...shared} code onChange={(e) => onChange(e.target.value)} rows={field.type === "long" ? 5 : 2} />
      ) : (
        <Input {...shared} autoComplete={field.type === "password" ? "new-password" : "off"} onChange={(e) => onChange(e.target.value)} type={field.type ?? "text"} />
      )}
    </div>
  );
}

function NewWebhook() {
  const t = useTranslations("webhooks");
  const { api } = useWebhooksApi();
  const [name, setName] = useState("");
  const [kind, setKind] = useState<DestinationKind>("webhook");
  const [values, setValues] = useState<Values>({});
  const [template, setTemplate] = useState("");
  const [topics, setTopics] = useState<Topic[]>(["deployment.succeeded", "deployment.failed"]);
  const destination = destinationOf(kind, values);
  const create = useChange(WEBHOOKS_KEY, async (to: Record<string, unknown>) => {
    const made = await api.create({ name, topics, destination: to, template: template.trim() || null });
    setName("");
    setValues({});
    setTemplate("");
    return made;
  });
  const toggle = (topic: Topic) =>
    setTopics((now) => (now.includes(topic) ? now.filter((x) => x !== topic) : [...now, topic]));
  const badTemplate = !validTemplate(template);
  const ready = name.trim() && destination && topics.length > 0 && !badTemplate;
  return (
    <Card className="flex flex-col gap-4 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">{t("out.new")}</h2>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="w-name">{t("name")}</Label>
          <Input autoComplete="off" id="w-name" maxLength={100} onChange={(e) => setName(e.target.value)} value={name} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="w-kind">{t("out.sendsTo")}</Label>
          <Select id="w-kind" onChange={(e) => { setKind(e.target.value as DestinationKind); setValues({}); }} value={kind}>
            {KINDS.map((k) => <option key={k} value={k}>{KIND_NAMES[k]}</option>)}
          </Select>
        </div>
        {FIELDS[kind].map((field) => (
          <DestinationField
            field={field}
            key={`${kind}-${field.key}`}
            onChange={(value) => setValues((now) => ({ ...now, [field.key]: value }))}
            value={values[field.key] ?? ""}
          />
        ))}
      </div>
      <fieldset className="m-0 flex min-w-0 flex-col border-0 p-0 gap-2">
        <legend className="p-0 pb-2 text-sm font-medium">{t("out.topics")}</legend>
        <div className="flex flex-wrap gap-x-5 gap-y-2">
          {TOPICS.map((topic) => (
            <label className="flex items-center gap-2 text-sm" key={topic}>
              <input checked={topics.includes(topic)} onChange={() => toggle(topic)} type="checkbox" />
              {t(`topics.${topic.replace(".", "_")}`)}
            </label>
          ))}
        </div>
      </fieldset>
      <details className="text-sm">
        <summary className="cursor-pointer font-medium">{t("out.template")}</summary>
        <div className="flex flex-col gap-1.5 pt-2">
          <Textarea aria-describedby="w-template-hint" aria-invalid={badTemplate} aria-label={t("out.template")} code id="w-template" onChange={(e) => setTemplate(e.target.value)} placeholder={TEMPLATE_EXAMPLE} rows={4} value={template} />
          <span className={badTemplate ? "text-xs text-destructive" : "text-xs text-muted-foreground"} id="w-template-hint">
            {badTemplate ? t("out.templateBad") : t("out.templateHint")}
          </span>
        </div>
      </details>
      <div className="flex flex-wrap items-center gap-3">
        <Button disabled={!ready || create.isPending} onClick={() => destination && create.mutate(destination)}>{t("create")}</Button>
        {create.error ? <p className="text-sm text-destructive" role="alert">{create.error.message}</p> : null}
      </div>
      {create.data?.secret ? <SecretOnce secret={create.data.secret} /> : null}
    </Card>
  );
}

function Actions({ hook }: { hook: Webhook }) {
  const t = useTranslations("webhooks");
  const { api, canWrite } = useWebhooksApi();
  const test = useChange("webhook-deliveries", () => api.test(hook.id));
  return (
    <span className="flex items-center justify-end gap-2">
      {test.error ? <Badge role="alert" variant="destructive">{test.error.message}</Badge> : null}
      {test.isSuccess ? <Badge role="status" variant="secondary">{t("out.testQueued")}</Badge> : null}
      {canWrite ? (
        <Button disabled={test.isPending || !hook.enabled} onClick={() => test.mutate(undefined)} size="sm" variant="outline">{t("out.test")}</Button>
      ) : null}
      <DeliveryHistory hook={hook} />
      {canWrite ? (
        <DeleteAction body={t("out.deleteBody")} invalidate={[[WEBHOOKS_KEY]]} path={api.path(hook.id)} title={t("deleteTitle", { name: hook.name })} />
      ) : null}
    </span>
  );
}

/** Addresses the platform tells about its events. */
export function Outgoing() {
  const t = useTranslations("webhooks");
  const { ws, api, canWrite } = useWebhooksApi();
  const { data, error } = useQuery({ queryKey: [WEBHOOKS_KEY, ws], queryFn: api.list, enabled: Boolean(ws) });
  const toggle = useChange(WEBHOOKS_KEY, api.toggle);
  const failed = error ?? toggle.error;
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-muted-foreground">{t("out.intro")}</p>
      {canWrite ? <NewWebhook /> : null}
      {failed ? <p className="text-sm text-destructive" role="alert">{failed.message}</p> : null}
      <DataTable<Webhook>
        columns={[
          { key: "name", header: t("name") },
          { key: "host", header: t("out.sendsTo"), render: (h) => <span className="flex flex-col"><span>{KIND_NAMES[h.kind]}</span><span className="break-all font-mono text-xs text-muted-foreground">{h.target}</span></span> },
          {
            key: "topics", header: t("out.topics"),
            render: (h) => (
              <span className="flex flex-wrap gap-1">
                {h.topics.map((topic) => <Badge key={topic} variant="secondary">{t(`topics.${topic.replace(".", "_")}`)}</Badge>)}
              </span>
            ),
          },
          {
            key: "enabled", header: t("enabled"), align: "center",
            render: (h) => (
              <span className="relative">
                <label className="sr-only" htmlFor={`w-on-${h.id}`}>{t("enabledOf", { name: h.name })}</label>
                <Switch checked={h.enabled} disabled={!canWrite} id={`w-on-${h.id}`} onCheckedChange={() => toggle.mutate(h)} />
              </span>
            ),
          },
          { key: "id", header: "", align: "right", render: (h) => <Actions hook={h} /> },
        ]}
        data={data}
        emptyLabel={t("out.empty")}
        getRowKey={(h) => h.id}
        hoverable
      />
    </div>
  );
}
