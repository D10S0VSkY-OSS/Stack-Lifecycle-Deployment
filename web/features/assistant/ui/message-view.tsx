import type { Message } from "@ag-ui/client";
import { Markdown } from "@sld/ui/markdown";
import styles from "./chat.module.css";
import { textOf } from "../lib/conversation-history";
import { visibleText } from "../lib/hidden-context";
import { askedAlready } from "../lib/repeated-question";
import { rendererFor } from "./tools/registry";
import type { ToolProps } from "./tools/tool-props";

export type ChatContext = Pick<ToolProps, "running" | "send"> & {
  claimLive?: (toolCallId: string) => boolean;
};

type Props = { message: Message; all: Message[]; chat: ChatContext; streaming: boolean };

/** One message: user text, assistant Markdown, and each tool call through its renderer. */
export function MessageView({ message, all, chat, streaming }: Props) {
  if (message.role === "user") {
    const text = textOf(message.content);
    return (
      <li className={styles.user}>
        {visibleText(text)}
      </li>
    );
  }
  if (message.role !== "assistant") return null;
  const text = textOf(message.content);
  const followUp = nextUserText(all, message.id);
  return (
    <>
      {(text || streaming) && (
        <li className={styles.assistant}>
          <Markdown>{text}</Markdown>
          {streaming && <span className={styles.caret} aria-hidden="true" />}
        </li>
      )}
      {message.toolCalls?.map((call) => {
        const Renderer = rendererFor(call.function.name);
        if (!Renderer || askedAlready(all, call.id)) return null;
        return (
          <Renderer
            key={call.id}
            running={chat.running}
            send={chat.send}
            claimLive={() => chat.claimLive?.(call.id) ?? false}
            name={call.function.name}
            args={call.function.arguments}
            result={resultOf(all, call.id)}
            followUp={followUp}
          />
        );
      })}
    </>
  );
}

function resultOf(all: Message[], toolCallId: string) {
  const found = all.find((m) => m.role === "tool" && m.toolCallId === toolCallId);
  return found?.role === "tool" ? { text: textOf(found.content), error: found.error } : undefined;
}

/** The person's next message after this one, if any (answers a question asked here). */
export function nextUserText(all: Message[], messageId: string): string | undefined {
  const later = all.slice(all.findIndex((m) => m.id === messageId) + 1);
  const reply = later.find((m) => m.role === "user");
  return reply ? textOf(reply.content) : undefined;
}
