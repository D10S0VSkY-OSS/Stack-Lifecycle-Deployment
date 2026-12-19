import type { Message } from "@ag-ui/client";
import { expect, it } from "vitest";
import { askedAlready } from "./repeated-question";

const ask = (id: string, text: string, name = "ui_ask_choice") =>
  [
    {
      id: `a${id}`,
      role: "assistant",
      toolCalls: [{ id, type: "function", function: { name, arguments: "{}" } }],
    },
    { id: `r${id}`, role: "tool", toolCallId: id, content: text },
  ] as Message[];
const user = (id: string) => ({ id, role: "user", content: "x" }) as Message;

it("hides only the same question asked again in the same answer", () => {
  const all = [
    user("u1"),
    ...ask("1", "A"),
    ...ask("2", "A"),
    ...ask("3", "B"),
    user("u2"),
    ...ask("4", "A"),
  ];
  expect(["1", "2", "3", "4"].map((id) => askedAlready(all, id))).toEqual([
    false,
    true,
    false,
    false,
  ]);
});

it("leaves other tools alone: each one does something", () => {
  const all = [...ask("1", "{}", "ui_toggle_theme"), ...ask("2", "{}", "ui_toggle_theme")];
  expect(askedAlready(all, "2")).toBe(false);
});
