"use client";

import { useTranslations } from "@/lib/i18n-client";
import { usePathname } from "next/navigation";
import { JumpToBottom, useStickToBottom } from "@sld/ui/stick-to-bottom";
import { useEffect, useState } from "react";
import { screenContext, withContext } from "../lib/hidden-context";
import { useSaveConversation } from "../lib/use-conversations";
import { useAssistantAgent } from "../lib/use-assistant-agent";
import { Composer } from "./composer";
import { useAssistantDock } from "./dock-context";
import { RunError } from "./run-error";
import { WorkingSpinner } from "./working-spinner";
import { MessageView } from "./message-view";
import styles from "./chat.module.css";

/** Lets the mascot know a reply is being written (it types meanwhile). */
function useShareRunning(running: boolean) {
  const { setRunning } = useAssistantDock();
  useEffect(() => {
    setRunning(running);
    return () => setRunning(false);
  }, [running, setRunning]);
}

type Send = (text: string) => Promise<unknown>;

/** Questions say which screen they come from (for example an open deployment). */
function useScreenSend(send: Send): Send {
  const pathname = usePathname();
  return (text) => {
    const context = screenContext(pathname);
    return send(context ? withContext(text, context) : text);
  };
}

/** Keeps the newest text in view while the reader stays at the bottom of the log. */
function useFollowLog(send: Send) {
  const stick = useStickToBottom<HTMLDivElement>();
  // The person's own message always brings the end back into view.
  const sendAndFollow = (text: string) => {
    stick.jumpToBottom(false);
    void send(text);
  };
  return { stick, sendAndFollow };
}

/** Sends a prompt handed over by another screen (for example "ask the assistant about this"). */
function useInitialPrompt(
  prompt: string | null | undefined,
  onSent: (() => void) | undefined,
  send: (text: string) => Promise<unknown>,
) {
  // The parent clears the prompt once sent; under Strict Mode the first agent is discarded
  // and the effect re-runs on the fresh one, so the prompt still goes out exactly once.
  useEffect(() => {
    if (!prompt) return;
    void send(prompt);
    onSent?.();
  }, [prompt, onSent, send]);
}

/** The agent on the conversation the dock shows, saved after each run with history on. */
function useSessionAgent() {
  const { session, keep } = useAssistantDock();
  const save = useSaveConversation();
  return useAssistantAgent(session, (messages) => {
    keep(messages);
    save?.(messages);
  });
}

type Props = { initialPrompt?: string | null; onPromptSent?: () => void };

export default function AssistantChat({ initialPrompt, onPromptSent }: Props) {
  const t = useTranslations("assistant");
  const { messages, running, failed, send, stop, claimLive } =
    useSessionAgent();
  useShareRunning(running);
  const { stick, sendAndFollow } = useFollowLog(useScreenSend(send));
  const common = useTranslations("common");

  useInitialPrompt(initialPrompt, onPromptSent, send);
  const lastAssistantId = messages.findLast((m) => m.role === "assistant")?.id;
  const chat = { running, send: sendAndFollow, claimLive };
  return (
    <div className={styles.chat}>
      <div className={styles.logFrame}>
        <div
          ref={stick.ref}
          onScroll={stick.onScroll}
          className={styles.log}
          role="log"
          aria-live="polite"
          aria-label={t("conversation")}
        >
          <ol className={styles.messages}>
            {messages.length === 0 && (
              <li className={styles.empty}>{t("empty")}</li>
            )}
            {messages.map((message) => (
              <MessageView
                key={message.id}
                message={message}
                all={messages}
                chat={chat}
                streaming={running && message.id === lastAssistantId}
              />
            ))}
            {running && <Working />}
          </ol>
        </div>
        <JumpToBottom
          visible={!stick.pinned}
          label={common("jumpToBottom")}
          onClick={() => stick.jumpToBottom()}
        />
      </div>
      {failed && <RunError className={styles.error} code={failed} />}
      <ChatInput running={running} send={sendAndFollow} onStop={stop} />
    </div>
  );
}

type InputProps = {
  running: boolean;
  send: (text: string) => void;
  onStop: () => void;
};

/** The text being written. */
function ChatInput({ running, send, onStop }: InputProps) {
  const t = useTranslations("assistant");
  const [draft, setDraft] = useState("");
  const submit = () => {
    if (running || !draft.trim()) return;
    send(draft.trim());
    setDraft("");
  };
  return (
    <Composer
      id="assistant-input"
      draft={draft}
      running={running}
      onDraft={setDraft}
      onSubmit={submit}
      onStop={onStop}
    />
  );
}

function Working() {
  const t = useTranslations("assistant");
  return (
    <li className={styles.working}>
      <WorkingSpinner label={t("working")} />
    </li>
  );
}
