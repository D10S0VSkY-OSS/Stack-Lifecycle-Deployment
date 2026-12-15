import { Badge, Card } from "@sld/ui";
import type { Deployment } from "@/lib/sld";
import { useIntlTag, useTranslations } from "@/lib/i18n-client";
import { policyBlocked } from "../lib/policy";

/** Why the last OPA decision stopped this deployment; nothing when it did not. */
export function PolicyDecisionCard({ deploy }: { deploy: Deployment }) {
  const t = useTranslations("deploys.policy");
  const tag = useIntlTag();
  const last = deploy.policy_decision;
  if (!last || !policyBlocked(deploy)) return null;
  return (
    <Card className="flex flex-col gap-3 border-destructive p-5 text-sm">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="font-semibold text-foreground">{t("title")}</h2>
        <Badge variant="destructive">{t(`decision.${last.decision}`)}</Badge>
        <Badge variant="secondary">{t(`phase.${last.phase}`)}</Badge>
      </div>
      {last.reasons.length > 0 ? (
        <div>
          <span className="text-muted-foreground">{t("reasons")}</span>
          <ul className="mt-1 list-disc pl-5">
            {last.reasons.map((reason) => <li key={reason}>{reason}</li>)}
          </ul>
        </div>
      ) : null}
      <dl className="grid grid-cols-2 gap-x-8 gap-y-1">
        <dt className="text-muted-foreground">{t("version")}</dt>
        <dd className="font-mono">{last.policy_version || t("noVersion")}</dd>
        <dt className="text-muted-foreground">{t("decidedAt")}</dt>
        <dd><time dateTime={last.decided_at}>{new Date(last.decided_at).toLocaleString(tag)}</time></dd>
      </dl>
    </Card>
  );
}
