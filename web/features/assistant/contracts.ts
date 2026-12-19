import { AVATARS, DEFAULT_AVATAR, type Avatar } from "./lib/kiboop-avatars";
import { z } from "zod";

/** Kinds the routines raise today; unknown kinds still render with their own text. */
export const NOTICE_KINDS = [
  "failed_deployment",
  "drift_detected",
  "policy_violation",
  "schedule_run_failed",
  "cost_spike",
] as const;
export const NOTICE_STATES = ["unread", "read", "dismissed"] as const;
export type NoticeState = (typeof NOTICE_STATES)[number];

export const NoticeSchema = z.object({
  id: z.coerce.string(),
  kind: z.string(),
  severity: z.enum(["info", "warning", "high"]).catch("info"),
  status: z.enum(["open", "resolved"]).catch("open"),
  state: z.enum(NOTICE_STATES).catch("unread"),
  title: z.string(),
  body: z.string().default(""),
  impact_usd: z.coerce.number().nullable().optional(),
  evidence: z.array(z.object({ label: z.string(), href: z.string() })).default([]),
  facts: z.record(z.string(), z.unknown()).default({}),
  last_seen: z.string().optional(),
});
export type Notice = z.infer<typeof NoticeSchema>;

export const NoticePageSchema = z.object({
  items: z.array(NoticeSchema),
  next_cursor: z.string().nullable().optional(),
});
export type NoticePage = z.infer<typeof NoticePageSchema>;

export const UnreadSchema = z.object({ unread: z.number() });

/** The Kiboop the person picked; an older API, or a retired mascot body, reads as the default. */
export const LookSchema = z.object({ avatar: z.enum(AVATARS).catch(DEFAULT_AVATAR) });
export type Look = { avatar: Avatar };

/** What a person connects the assistant with; the API says which, never the secret. */
export const CONNECTION_KINDS = [
  "claude_subscription",
  "anthropic_api",
  "anthropic_gateway",
  "codex_subscription",
  "openai_api",
] as const;
export type ConnectionKind = (typeof CONNECTION_KINDS)[number];

export const ConnectionSchema = z.object({
  configured: z.boolean(),
  kind: z.enum(CONNECTION_KINDS).nullable(),
  model: z.string().nullable(),
  base_url: z.string().nullable(),
  updated_at: z.string().nullable(),
});
export type Connection = z.infer<typeof ConnectionSchema>;

export type ConnectionIn = {
  kind: ConnectionKind;
  /** Left out to keep the saved one. */
  secret?: string;
  model: string | null;
  base_url: string | null;
};

/** Caps of a saved conversation; the API enforces the same ones. */
export const HISTORY_LIMITS = { messages: 100, text: 16_000, total: 200_000, title: 120 };
const Ref = z.string().min(1).max(128);

export const StoredMessageSchema = z.object({
  id: Ref,
  role: z.enum(["user", "assistant", "tool"]),
  content: z.string().max(HISTORY_LIMITS.text),
  tool_calls: z
    .array(z.object({ id: Ref, name: Ref, arguments: z.string().max(HISTORY_LIMITS.text) }))
    .max(20)
    .optional(),
  tool_call_id: Ref.optional(),
  error: z.string().max(2_000).optional(),
});
export type StoredMessage = z.infer<typeof StoredMessageSchema>;

export const ConversationInSchema = z.object({
  title: z.string().min(1).max(HISTORY_LIMITS.title),
  messages: z.array(StoredMessageSchema).min(1).max(HISTORY_LIMITS.messages),
});
export type ConversationIn = z.infer<typeof ConversationInSchema>;

export const ConversationSummarySchema = z.object({
  id: z.string(),
  title: z.string(),
  updated_at: z.string(),
});
export type ConversationSummary = z.infer<typeof ConversationSummarySchema>;

/** The API answers null for a field that a message does not have. */
const orNull = <T extends z.ZodType>(field: T) => field.nullish().transform((v) => v ?? undefined);

export const ConversationSchema = ConversationSummarySchema.extend({
  messages: z.array(
    StoredMessageSchema.extend({
      tool_call_id: orNull(Ref),
      error: orNull(z.string().max(2_000)),
    }),
  ),
});
