import { expect, it } from "vitest";
import { ConversationSchema } from "./contracts";

it("reads a saved conversation whose empty fields come as null", () => {
  const message = { id: "m1", role: "user", content: "hola", tool_calls: [] };
  const found = ConversationSchema.parse({
    id: "c1",
    title: "hola",
    updated_at: "2026-12-17T10:16:18",
    messages: [{ ...message, tool_call_id: null, error: null }],
  });
  expect(found.messages[0]).toMatchObject(message);
  expect(found.messages[0].tool_call_id).toBeUndefined();
});
