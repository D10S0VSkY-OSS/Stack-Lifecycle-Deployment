import { z } from "zod";
import { sld } from "@/lib/sld";
import {
  type ConnectionIn,
  ConnectionSchema,
  ConversationInSchema,
  ConversationSchema,
  ConversationSummarySchema,
  LookSchema,
  type Look,
  NOTICE_STATES,
  NoticePageSchema,
  NoticeSchema,
  UnreadSchema,
} from "./contracts";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { assistantPaths } from "./endpoints";

/** Client calls through the cookie BFF; a missing endpoint throws and the UI shows its
 * empty state. Every payload is validated, since the backend may lag behind the web. */
const Id = z.string().regex(/^[A-Za-z0-9_-]{1,64}$/);
const PAGE_SIZE = 10;
const json = (body: unknown) => ({ body: JSON.stringify(body) });

/** The assistant calls of one workspace. */
export function assistantApi(ws: string) {
  // Resolved per call, like deployApi: no workspace yet (SSR) must not throw on render.
  const paths = () => assistantPaths(ws);
  async function listNotices(cursor?: string) {
    const query = new URLSearchParams({ limit: String(PAGE_SIZE) });
    if (cursor) query.set("cursor", cursor);
    return NoticePageSchema.parse(await sld(`${paths().notices}?${query}`));
  }

  async function unreadNotices() {
    return UnreadSchema.parse(await sld(paths().noticesUnread)).unread;
  }

  /** Read or dismissed, only for the person asking. */
  async function setNoticeState(noticeId: string, state: unknown) {
    const body = { state: z.enum(NOTICE_STATES).parse(state) };
    const path = paths().noticeState(Id.parse(noticeId));
    return NoticeSchema.parse(await sld(path, { method: "PUT", ...json(body) }));
  }

  async function getLook(): Promise<Look> {
    return LookSchema.parse(await sld(paths().look)) as Look;
  }

  async function updateLook(look: unknown): Promise<Look> {
    const parsed = LookSchema.parse(look);
    return LookSchema.parse(
      await sld(paths().look, { method: "PUT", ...json(parsed) }),
    ) as Look;
  }

  async function getConnection() {
    return ConnectionSchema.parse(await sld(paths().connection));
  }

  async function saveConnection(connection: ConnectionIn) {
    return ConnectionSchema.parse(
      await sld(paths().connection, { method: "PUT", ...json(connection) }),
    );
  }

  async function deleteConnection() {
    await sld(paths().connection, { method: "DELETE" });
  }

  async function listConversations() {
    return z.array(ConversationSummarySchema).parse(await sld(paths().conversations));
  }

  async function getConversation(conversationId: string) {
    const path = paths().conversation(Id.parse(conversationId));
    return ConversationSchema.parse(await sld(path));
  }

  /** Saves the chat as the person sees it; the API keeps only the most recent ones. */
  async function saveConversation(conversationId: string, conversation: unknown) {
    const body = ConversationInSchema.parse(conversation);
    const path = paths().conversation(Id.parse(conversationId));
    return ConversationSummarySchema.parse(await sld(path, { method: "PUT", ...json(body) }));
  }

  async function deleteConversation(conversationId: string) {
    await sld(paths().conversation(Id.parse(conversationId)), { method: "DELETE" });
  }
  return { listNotices, unreadNotices, setNoticeState, getLook, updateLook, getConnection, saveConnection, deleteConnection, listConversations, getConversation, saveConversation, deleteConversation };
}

/** The assistant client of the active workspace; `ready` once there is one to ask. */
export function useAssistantApi() {
  const slug = useWorkspaces().current?.slug ?? "";
  return { ...assistantApi(slug), ready: Boolean(slug) };
}
