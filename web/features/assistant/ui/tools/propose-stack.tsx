"use client";

import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";
import { propose } from "@/features/create/lib/flow";
import { ProposalSchema } from "@/features/create/lib/proposal";
import { Pipeline } from "@/features/create/ui/pipeline";
import { useTranslations } from "@/lib/i18n-client";
import { parseJson } from "../../lib/ui-tools";
import { DebugTool } from "./debug-tool";
import type { ToolProps } from "./tool-props";
import styles from "./tools.module.css";

/** A stack Kiboop proposes. A live one sets off (to the plan at most); one replayed from
 *  the history only shows how it stands. */
export function ProposeStack(props: ToolProps) {
  const t = useTranslations("create");
  const beside = usePathname() === "/create"; // that page already shows the steps
  const text = props.result?.error ? undefined : props.result?.text;
  const proposal = parseJson(ProposalSchema, text);
  const { claimLive } = props;
  const arrived = useRef(proposal);
  arrived.current = proposal;
  useEffect(() => {
    if (arrived.current && claimLive?.()) propose(arrived.current);
  }, [text, claimLive]);
  if (!props.result) return null;
  if (!proposal) return props.result.error ? null : <DebugTool {...props} />;
  const what = (proposal.spec.summary || proposal.stack_name).replace(/\.+$/, "");
  return (
    <li className={styles.card}>
      {beside ? (
        <p className={styles.title}>{t("following", { what })}</p>
      ) : (
        <Pipeline ask={props.send} proposal={proposal} />
      )}
    </li>
  );
}
