import { useState } from "react";
import { StatusDot } from "@sld/ui/progress";
import { useTranslations } from "@/lib/i18n-client";
import type { Deployment } from "@/lib/sld";
import { STAGES, STAGE_LOOK, type DeployStage } from "../lib/stage";
import { COLUMN_PAGE, useShowMore } from "../lib/use-show-more";
import { DeployCard } from "./deploy-card";
import styles from "./board.module.css";
import { useMoney } from "@/lib/use-money";


function Column({
  stage,
  deploys,
  stages,
}: {
  stage: DeployStage;
  deploys: Deployment[];
  stages: Map<number, DeployStage>;
}) {
  const t = useTranslations("deployments");
  const ts = useTranslations("stages");
  const money = useMoney();
  const [opened, setOpened] = useState(false);
  const page = useShowMore(deploys.length);
  const monthly = deploys.reduce((sum, d) => sum + (d.cost?.monthly ?? 0), 0);
  const headingId = `col-${stage}`;
  const empty = deploys.length === 0;
  const title = (
    <>
      <StatusDot tone={STAGE_LOOK[stage].tone} />
      <span className={styles.columnName}>{ts(stage)}</span>
      <span className={styles.columnCount}>{deploys.length}</span>
    </>
  );
  // An empty column folds into a narrow strip so every column fits; a click opens it.
  if (empty && !opened) {
    return (
      <section aria-labelledby={headingId} className={styles.column} data-collapsed="true">
        <h2 className={styles.columnTitle} id={headingId}>
          <button
            aria-expanded={false}
            className={styles.columnToggle}
            onClick={() => setOpened(true)}
            title={ts(stage)}
            type="button"
          >
            {title}
          </button>
        </h2>
      </section>
    );
  }
  return (
    <section aria-labelledby={headingId} className={styles.column}>
      <header className={styles.columnHead}>
        <h2 className={styles.columnTitle} id={headingId}>
          {empty ? (
            <button
              aria-expanded
              className={styles.columnToggle}
              onClick={() => setOpened(false)}
              type="button"
            >
              {title}
            </button>
          ) : (
            title
          )}
        </h2>
        <span className={styles.columnSum}>
          {monthly
            ? `${money(monthly, deploys.find((d) => d.cost?.currency)?.cost?.currency ?? "USD")} ${t("perMonth")}`
            : "—"}
        </span>
      </header>
      <ul className={styles.cards} ref={page.rootRef}>
        {deploys.slice(0, page.visible).map((deploy) => (
          <li key={deploy.id}>
            <DeployCard deploy={deploy} stage={stages.get(deploy.id) ?? stage} />
          </li>
        ))}
        {deploys.length === 0 ? <li className={styles.emptyColumn}>{t("emptyColumn")}</li> : null}
        {page.hasMore ? (
          // Scrolling it into view loads the next page; keyboard users press it.
          <li className={styles.moreRow} ref={page.sentinelRef}>
            <button className={styles.more} onClick={page.more} type="button">
              {t("showMore")}
            </button>
          </li>
        ) : null}
      </ul>
      {deploys.length > COLUMN_PAGE ? (
        <p aria-live="polite" className="sld-visually-hidden">
          {t("shownOf", { shown: page.visible, total: deploys.length })}
        </p>
      ) : null}
    </section>
  );
}

/** Deployments grouped by the state of their last run. */
export function DeployBoard({
  deploys,
  stages,
}: {
  deploys: Deployment[];
  stages: Map<number, DeployStage>;
}) {
  return (
    <div className={styles.board}>
      {STAGES.map((stage) => (
        <Column
          deploys={deploys.filter((d) => stages.get(d.id) === stage)}
          key={stage}
          stage={stage}
          stages={stages}
        />
      ))}
    </div>
  );
}
