"use client";

import Link from "next/link";
import { useStacks } from "@/features/stacks/lib/queries";
import { useTranslations } from "@/lib/i18n-client";
import { TEMPLATES, availableTemplates, type TemplateId } from "../../lib/templates";
import styles from "./list.module.css";
import { FlowCover } from "./flow-cover";

function TemplateCard({ id, stacks }: { id: TemplateId; stacks: string[] }) {
  const t = useTranslations("workflowList");
  const steps = TEMPLATES[id](stacks);
  const name = t(`templateCards.${id}.name`);
  return (
    <li>
      <Link
        aria-label={t("useTemplate", { name })}
        className={styles.card}
        href={`/workflows/new?template=${id}`}
      >
        <FlowCover steps={steps} />
        <span className={styles.body}>
          <span className={`${styles.name} ${styles.wrap}`}>{name}</span>
          <span className={styles.muted}>{t(`templateCards.${id}.text`)}</span>
          <span className={styles.meta}>{t("steps", { count: Object.keys(steps).length })}</span>
        </span>
      </Link>
    </li>
  );
}

/** "Start from a template": each card opens the builder on that template, as before. */
export function TemplateGallery() {
  const t = useTranslations("workflowList");
  const stacks = (useStacks().data ?? []).map((s) => s.stack_name);
  return (
    <section aria-labelledby="wf-templates" className={styles.section}>
      <div className={styles.sectionHead}>
        <h2 className={styles.sectionTitle} id="wf-templates">
          {t("templatesTitle")}
        </h2>
        <p className={styles.sectionHint}>{t("templatesHint")}</p>
      </div>
      <ul className={styles.grid}>
        {availableTemplates(stacks).map((id) => (
          <TemplateCard id={id} key={id} stacks={stacks} />
        ))}
      </ul>
    </section>
  );
}
