"use client";

import { Button } from "@sld/ui";
import { Skeleton } from "@sld/ui/skeleton";
import dynamic from "next/dynamic";
import { useState } from "react";
import { useAssistantDock } from "@/features/assistant/ui/dock-context";
import { useTranslations } from "@/lib/i18n-client";
import { useLatestProposal } from "../lib/flow";
import { STEPS } from "../lib/steps";
import { MonorepoForm } from "./monorepo-form";
import { Pipeline } from "./pipeline";
import styles from "./pipeline.module.css";
import { useMonorepo } from "./use-creation";

const AssistantChat = dynamic(() => import("@/features/assistant/ui/assistant-chat"), {
  ssr: false,
  loading: () => <Skeleton height={120} />,
});
const IDEAS = ["files", "network", "database", "web"] as const;

/** Before the first proposal: the same steps, so people know what will happen. */
function Waiting() {
  const t = useTranslations("create");
  return (
    <section className={styles.pipeline}>
      <p className={styles.title}>{t("how")}</p>
      <ol className={styles.steps}>
        {STEPS.map((key, index) => (
          <li className={styles.step} data-state="todo" key={key}>
            <span className={styles.mark}>{index + 1}</span>
            <div className={styles.body}>
              <p className={styles.name}>{t(`steps.${key}.now`)}</p>
            </div>
          </li>
        ))}
      </ol>
      <p className={styles.note}>{t("promise")}</p>
    </section>
  );
}

function Repository() {
  const t = useTranslations("create");
  const repo = useMonorepo();
  const [editing, setEditing] = useState(false);
  if (!repo.isSuccess) return null;
  if (!repo.data.git_repo || editing) {
    return <MonorepoForm current={repo.data.git_repo} onDone={() => setEditing(false)} />;
  }
  return (
    <p className={styles.note}>
      {t("repo.savedIn", { repo: repo.data.git_repo })}{" "}
      <Button onClick={() => setEditing(true)} size="sm" variant="ghost">
        {t("repo.change")}
      </Button>
    </p>
  );
}

/** Ask on the left, watch it happen on the right. */
export function CreateView() {
  const t = useTranslations("create");
  const dock = useAssistantDock();
  const proposal = useLatestProposal();
  const [prompt, setPrompt] = useState<string | null>(null);
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
        <p className={styles.note}>{t("subtitle")}</p>
      </div>
      <Repository />
      <div className={styles.view}>
        <div className={styles.chat}>
          <div className={styles.ideas}>
            {IDEAS.map((idea) => (
              <Button
                disabled={dock.running}
                key={idea}
                onClick={() => setPrompt(t(`ideas.${idea}.prompt`))}
                size="sm"
                variant="outline"
              >
                {t(`ideas.${idea}.label`)}
              </Button>
            ))}
          </div>
          <div className="min-h-0 flex-1">
            <AssistantChat
              initialPrompt={prompt}
              key={dock.session.id}
              onPromptSent={() => setPrompt(null)}
            />
          </div>
        </div>
        <div className={styles.side}>
          {proposal ? (
            <Pipeline ask={setPrompt} key={proposal.stack_name} proposal={proposal} />
          ) : (
            <Waiting />
          )}
        </div>
      </div>
    </div>
  );
}
