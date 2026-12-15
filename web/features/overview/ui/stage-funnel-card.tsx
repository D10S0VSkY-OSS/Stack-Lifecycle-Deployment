import { StageFunnel } from "@sld/ui/stage-funnel";
import { percent } from "@/features/deployments/lib/metrics";
import { STAGES, STAGE_LOOK, type DeployStage } from "@/features/deployments/lib/stage";
import { useTranslations } from "@/lib/i18n-client";
import styles from "./kpis.module.css";

/** How many deployments sit in each state, as a left-to-right funnel. */
export function StageFunnelCard({ counts }: { counts: Record<DeployStage, number> }) {
  const t = useTranslations("overview");
  const ts = useTranslations("stages");
  const total = STAGES.reduce((sum, stage) => sum + counts[stage], 0);
  const stages = STAGES.map((stage) => ({
    id: stage,
    label: ts(stage),
    value: counts[stage],
    tone: STAGE_LOOK[stage].tone,
    caption: t("share", { pct: percent(counts[stage], total) }),
  }));
  return (
    <section className={`sld-card ${styles.funnel}`}>
      <header className={styles.funnelHead}>
        <h2 className={styles.funnelTitle}>{t("funnel")}</h2>
        {total ? (
          <span className={styles.funnelSummary}>
            {t("funnelSummary", { pct: percent(counts.deployed, total) })}
          </span>
        ) : null}
      </header>
      <div className={styles.funnelBody}>
        {total ? (
          <StageFunnel label={t("funnel")} stages={stages} />
        ) : (
          <p className={styles.empty}>{t("funnelEmpty")}</p>
        )}
      </div>
    </section>
  );
}
