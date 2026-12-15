import Link from "next/link";
import { Badge } from "@sld/ui";
import { Avatar } from "@sld/ui/avatar";
import { useMemberAvatar } from "@/features/members/lib/avatar";
import { Progress } from "@sld/ui/progress";
import { Clock } from "lucide-react";
import { StackIconByName } from "@/features/stacks/ui/stack-icon-by-name";
import { EngineBadge } from "@sld/ui/engine-badge";
import { engineOf } from "../lib/kinds";
import { OpenLogsButton } from "@/features/deploy-logs/ui/open-logs-button";
import { useTranslations } from "@/lib/i18n-client";
import type { Deployment } from "@/lib/sld";
import { costLabel } from "../lib/cost-label";
import { awaitingApproval } from "../lib/filters";
import { policyBlocked } from "../lib/policy";
import { daysSince } from "../lib/metrics";
import { STAGE_LOOK, type DeployStage } from "../lib/stage";
import styles from "./board.module.css";
import { useMoney } from "@/lib/use-money";


/** The one flag worth seeing first: a policy block, powered off, drift, approval, protection, or the action. */
function CardBadge({ deploy }: { deploy: Deployment }) {
  const t = useTranslations("deployments");
  if (policyBlocked(deploy)) return <Badge variant="destructive">{t("policyBadge")}</Badge>;
  if (deploy.power_status === "off" || deploy.power_status === "partial") {
    const label = t(deploy.power_status === "off" ? "powerOff" : "powerPartial");
    return <Badge title={t("powerHint")} variant="warning">{label}</Badge>;
  }
  if (deploy.drift) return <Badge variant="warning">{t("drift")}</Badge>;
  if (awaitingApproval(deploy)) return <Badge variant="warning">{t("approvalBadge")}</Badge>;
  if (deploy.protected) return <Badge variant="secondary">{t("protected")}</Badge>;
  return (
    <Badge variant={deploy.action === "Destroy" ? "destructive" : "secondary"}>
      {deploy.action}
    </Badge>
  );
}

export function DeployCard({ deploy, stage }: { deploy: Deployment; stage: DeployStage }) {
  const t = useTranslations("deployments");
  const money = useMoney();
  const look = STAGE_LOOK[stage];
  const cost = costLabel(deploy.cost);
  const avatarOf = useMemberAvatar();
  return (
    <article className={styles.card}>
      <header className={styles.cardHead}>
        <Avatar decorative name={deploy.name} shape="square" size={32} tone={look.tone} />
        <span className={styles.cardTitles}>
          <Link className={styles.cardName} href={`/deploys/${deploy.id}`}>
            {deploy.name}
          </Link>
          <span className={styles.cardSub}>
            <StackIconByName name={deploy.stack_name} size={14} />
            <span className={styles.cardSubText}>
              {deploy.stack_name} · {deploy.environment}
            </span>
          </span>
        </span>
      </header>
      <EngineBadge engine={engineOf(deploy)} />
      <div className={styles.cardMid}>
        <span className={styles.amount}>
          {cost.kind === "amount" ? (
            <>
              {money(cost.monthly, cost.currency)}
              <small>{t("perMonth")}</small>
              {cost.unpriced ? <small> · {t("unpriced", { count: cost.unpriced })}</small> : null}
            </>
          ) : (
            <small>{t(cost.kind === "usage" ? "usageCost" : "noEstimate")}</small>
          )}
        </span>
        <CardBadge deploy={deploy} />
      </div>
      <Progress
        label={t("progress", { name: deploy.name })}
        tone={look.tone}
        value={look.progress}
      />
      <footer className={styles.cardFoot}>
        <Avatar name={deploy.username} size={24} src={avatarOf(deploy.username)} />
        <OpenLogsButton deployId={deploy.id} name={deploy.name} />
        <span className={styles.age}>
          <Clock aria-hidden size={13} />
          {t("inState", { days: daysSince(deploy.updated_at ?? deploy.created_at) })}
        </span>
      </footer>
    </article>
  );
}
