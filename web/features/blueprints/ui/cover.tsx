import { Plus } from "lucide-react";
import { TechLogo } from "@sld/ui/tech-logos";
import { EngineLogo } from "@/features/stacks/ui/engine-logo";
import { StackIcon } from "@/features/stacks/ui/stack-icon";
import { galleryUrl } from "@/features/stacks/lib/gallery";
import { TEMPLATES } from "@/features/workflows/lib/templates";
import { StepPreview } from "@/features/workflows/ui/list/step-preview";
import type { Blueprint } from "../lib/catalogue";
import styles from "./blueprints.module.css";

/** A blueprint's cover, decorative: its provider plus its service or engine, or its steps. */
export function Cover({ item, large }: { item: Blueprint; large?: boolean }) {
  const size = large ? styles.large : "";
  if (item.template) {
    return (
      <span aria-hidden className={`${styles.cover} ${styles.steps} ${size}`}>
        <StepPreview steps={TEMPLATES[item.template]([])} />
      </span>
    );
  }
  return (
    // The dark theme's tokens, so every mark is drawn for a black background.
    <span aria-hidden className={`${styles.cover} ${size}`} data-theme="dark">
      <StackIcon size={72} stack={{ ...item, stack_name: item.name }} />
      <Plus className={styles.plus} strokeWidth={1.5} />
      {item.service ? <img alt="" src={galleryUrl(item.service)} /> : (
        <span className={item.iac_type === "helm" || item.mark === "nextjs" ? styles.white : undefined}>
          {item.mark ? <TechLogo name={item.mark} size={72} /> : <EngineLogo iacType={item.iac_type} size={72} />}
        </span>
      )}
    </span>
  );
}
