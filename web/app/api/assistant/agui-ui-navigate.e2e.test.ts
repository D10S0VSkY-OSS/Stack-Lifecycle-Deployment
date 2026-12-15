/**
 * End to end through the running stack (opt-in: needs a live LLM):
 *   SLD_E2E_URL=http://localhost:3110 SLD_E2E_PASSWORD=… npx vitest run agui-ui-navigate
 * Asks the assistant through the BFF to go to deployments and expects a `ui_navigate`
 * tool call whose result navigates to /deploys.
 */
import { describe, expect, it } from "vitest";

const BASE = process.env.SLD_E2E_URL;
type AguiEvent = { type: string; toolCallId?: string; toolCallName?: string; content?: string };

async function login(): Promise<string> {
  const response = await fetch(`${BASE}/api/auth/login`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      username: process.env.SLD_E2E_USER ?? "admin",
      password: process.env.SLD_E2E_PASSWORD,
    }),
  });
  expect(response.ok).toBe(true);
  return (response.headers.get("set-cookie") ?? "").split(";")[0] ?? "";
}

async function ask(cookie: string, text: string): Promise<AguiEvent[]> {
  const response = await fetch(`${BASE}/api/api/v1/assistant/agui`, {
    method: "POST",
    headers: { "content-type": "application/json", accept: "text/event-stream", cookie },
    body: JSON.stringify({
      threadId: `e2e-${Date.now()}`,
      runId: `r-${Date.now()}`,
      messages: [{ id: "m1", role: "user", content: text }],
      tools: [],
      context: [],
      state: {},
      forwardedProps: {},
    }),
  });
  expect(response.status).toBe(200);
  const body = await response.text();
  return body
    .split("\n")
    .filter((line) => line.startsWith("data: "))
    .map((line) => JSON.parse(line.slice(6)) as AguiEvent);
}

describe.skipIf(!BASE)("assistant drives the UI (AG-UI through the BFF)", () => {
  it("answers «llévame a deployments» with a ui_navigate result", { timeout: 180_000 }, async () => {
    const events = await ask(await login(), "llévame a deployments");
    const start = events.find((e) => e.type === "TOOL_CALL_START" && e.toolCallName === "ui_navigate");
    expect(start, JSON.stringify(events.map((e) => e.type))).toBeDefined();
    const result = events.find((e) => e.type === "TOOL_CALL_RESULT" && e.toolCallId === start?.toolCallId);
    expect(JSON.parse(result?.content ?? "{}")).toMatchObject({ action: "navigate", path: "/deploys" });
    expect(events.at(-1)?.type).toBe("RUN_FINISHED");
  });
});
