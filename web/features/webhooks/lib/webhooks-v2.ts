import { pathId, pathKey } from "@/lib/path-id";
import { sld, sldAll } from "@/lib/sld";

export const TOPICS = [
  "deployment.started", "deployment.succeeded", "deployment.failed", "drift.detected", "workflow.finished",
] as const; // prettier-ignore
export type Topic = (typeof TOPICS)[number];

export const KINDS = ["webhook", "kafka", "pubsub", "event_hubs", "eventbridge"] as const;
export type DestinationKind = (typeof KINDS)[number];

/** Product names, the same in every language. */
export const KIND_NAMES: Record<DestinationKind, string> = {
  webhook: "Webhook",
  kafka: "Apache Kafka",
  pubsub: "Google Cloud Pub/Sub",
  event_hubs: "Azure Event Hubs",
  eventbridge: "AWS EventBridge",
};

export interface Field {
  key: string;
  type?: "password" | "long" | "headers" | "check" | "mechanism";
  optional?: boolean;
  example?: string;
}

/** What each destination asks for: the keys are the API's. */
export const FIELDS: Record<DestinationKind, readonly Field[]> = {
  webhook: [
    { key: "url", example: "https://" },
    { key: "headers", type: "headers", optional: true, example: "Authorization: Bearer …" },
  ],
  kafka: [
    { key: "servers", example: "broker-1.example.com:9093, broker-2.example.com:9093" },
    { key: "topic", example: "sld.events" },
    { key: "mechanism", type: "mechanism" },
    { key: "username", optional: true },
    { key: "password", type: "password", optional: true },
    { key: "tls", type: "check" },
  ],
  pubsub: [
    { key: "project", example: "my-project" },
    { key: "topic", example: "sld-events" },
    { key: "keyfile", type: "long", example: "{ … }" },
  ],
  event_hubs: [
    { key: "connection_string", type: "password", example: "Endpoint=sb://…" },
    { key: "hub", optional: true },
  ],
  eventbridge: [
    { key: "region", example: "eu-west-1" },
    { key: "bus", optional: true, example: "default" },
    { key: "access_key_id" },
    { key: "secret_access_key", type: "password" },
  ],
};

export const MECHANISMS = ["PLAIN", "SCRAM-SHA-256", "SCRAM-SHA-512"] as const;

/** "Name: value" lines as an object; null when a line has no name. */
export function parseHeaders(text: string): Record<string, string> | null {
  const lines = text.split("\n").map((line) => line.trim()).filter(Boolean);
  const pairs = lines.map((line) => [line.slice(0, line.indexOf(":")).trim(), line.slice(line.indexOf(":") + 1).trim()]);
  return lines.every((line) => line.indexOf(":") > 0) ? Object.fromEntries(pairs) : null;
}

const isObject = (text: string) => {
  try {
    const value: unknown = JSON.parse(text);
    return typeof value === "object" && value !== null && !Array.isArray(value);
  } catch {
    return false;
  }
};

/** The message shape is optional, and a JSON object when given. */
export const validTemplate = (text: string) => !text.trim() || isObject(text);

/** The destination to send, or null while something required is missing. */
export function destinationOf(kind: DestinationKind, values: Record<string, string>) {
  const out: Record<string, unknown> = { kind };
  for (const { key, type, optional } of FIELDS[kind]) {
    const value = (values[key] ?? "").trim();
    if (type === "check") out[key] = value !== "no";
    else if (type === "mechanism") out[key] = value || MECHANISMS[0];
    else if (type === "headers") {
      const headers = parseHeaders(value);
      if (!headers) return null;
      out[key] = headers;
    } else if (value) out[key] = value;
    else if (!optional) return null;
  }
  return out;
}

export interface WebhookCreate {
  name: string;
  topics: Topic[];
  destination: Record<string, unknown>;
  template: string | null;
}

export interface Webhook {
  id: string;
  name: string;
  kind: DestinationKind;
  target: string;
  topics: Topic[];
  enabled: boolean;
  created_at: string;
}

export interface Delivery {
  id: string;
  event: string;
  status: "pending" | "delivered" | "failed";
  attempts: number;
  response_status: number | null;
  error: string | null;
  next_attempt_at: string | null;
  created_at: string;
}

export interface Trigger {
  id: string;
  name: string;
  path: string;
  target_kind: "deployment" | "workflow";
  target_id: string;
  action: string;
  branch: string | null;
  variables: string[];
  enabled: boolean;
  created_at: string;
}

export interface TriggerCreate {
  name: string;
  target_kind: Trigger["target_kind"];
  target_id: number;
  action: string;
  branch: string | null;
  variables: string[];
}

export interface Call {
  id: string;
  status: "running" | "accepted" | "ignored" | "refused";
  detail: string | null;
  ref: string | null;
  created_at: string;
}

/** The answer to a creation: the only time the secret is sent. */
export type WithSecret<T, S = string> = T & { secret: S };

/** What each kind of target can be asked to do. */
export const ACTIONS: Record<Trigger["target_kind"], readonly string[]> = {
  deployment: ["plan", "drift", "apply", "destroy", "power_off", "power_on"],
  workflow: ["plan", "apply", "destroy"],
};

const HISTORY = 50; // the newest ones are what a person looks for

/** "tag, size" as names, without blanks or repeats. */
export const variableNames = (text: string) => [...new Set(text.split(/[\s,]+/).filter(Boolean))];

/** Webhooks (out) and triggers (in) of workspace `ws` (integrations:read|write). */
export function webhooksApi(ws: string) {
  // Resolved per call: before the workspace loads, building the client must not throw.
  const of = (kind: string) => `/api/v2/workspaces/${pathKey(ws)}/${kind}`;
  const one = (kind: string, id: string) => `${of(kind)}/${pathId(id)}`;
  const post = <T>(path: string, body?: unknown) =>
    sld<T>(path, { method: "POST", ...(body ? { body: JSON.stringify(body) } : {}) });
  const change = (path: string, enabled: boolean) => sld(path, { method: "PATCH", body: JSON.stringify({ enabled }) });
  return {
    list: () => sldAll<Webhook>(of("webhooks")),
    create: (body: WebhookCreate) => post<WithSecret<Webhook, string | null>>(of("webhooks"), body),
    toggle: (hook: Webhook) => change(one("webhooks", hook.id), !hook.enabled),
    path: (id: string) => one("webhooks", id),
    test: (id: string) => post<Delivery>(`${one("webhooks", id)}/tests`),
    deliveries: (id: string) => sldAll<Delivery>(`${one("webhooks", id)}/deliveries`, HISTORY, HISTORY),
    redeliver: (id: string, delivery: string) =>
      post<Delivery>(`${one("webhooks", id)}/deliveries/${pathId(delivery)}/redeliveries`),
    triggers: () => sldAll<Trigger>(of("webhook-triggers")),
    createTrigger: (body: TriggerCreate) => post<WithSecret<Trigger>>(of("webhook-triggers"), body),
    toggleTrigger: (t: Trigger) => change(one("webhook-triggers", t.id), !t.enabled),
    triggerPath: (id: string) => one("webhook-triggers", id),
    calls: (id: string) => sldAll<Call>(`${one("webhook-triggers", id)}/calls`, HISTORY, HISTORY),
  };
}
