"use client";

import Link from "next/link";
import { Boxes, GitCompareArrows, Rocket, Undo2, type LucideIcon } from "lucide-react";
import { useStacks } from "@/features/stacks/lib/queries";
import { useTranslations } from "@/lib/i18n-client";
import { TEMPLATES, availableTemplates, type TemplateId } from "../../lib/templates";
import styles from "./list.module.css";
import { StepPreview } from "./step-preview";

const ICONS: Record<TemplateId, LucideIcon> = {
  promote: Rocket,
  blueGreen: GitCompareArrows,
  rollback: Undo2,
  localstack: Boxes,
};

function TemplateCard({ id, stacks }: { id: TemplateId; stacks: string[] }) {
  const t = useTranslations("workflowList");
  const Icon = ICONS[id];
  const steps = TEMPLATES[id](stacks);
  const name = t(`templateCards.${id}.name`);
  return (
    <li>
      <Link
        aria-label={t("useTemplate", { name })}
        className={styles.card}
        href={`/workflows/new?template=${id}`}
      >
        <span className={styles.cardHead}>
          <span className={styles.icon}>
            <Icon aria-hidden size={18} />
          </span>
          <span className={styles.titles}>
            <span className={`${styles.name} ${styles.wrap}`}>{name}</span>
            <span className={styles.muted}>{t("steps", { count: Object.keys(steps).length })}</span>
          </span>
        </span>
        <span className={styles.muted}>{t(`templateCards.${id}.text`)}</span>
        <StepPreview steps={steps} />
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
