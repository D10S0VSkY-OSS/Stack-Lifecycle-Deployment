"use client";

import Link from "next/link";
import { Button, Card } from "@sld/ui";
import { CloudProviderIcon } from "@sld/ui/brand";
import { FormError } from "@/features/admin/ui/form-error";
import { deployHref, useStarter } from "@/features/blueprints/lib/use-catalogue";
import { STARTER_IDS, STARTERS, type StarterId } from "@/features/blueprints/lib/starters";
import { useCloudAccounts } from "@/features/cloud-accounts/lib/api";
import { useStacks } from "@/features/stacks/lib/queries";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import styles from "./first-steps.module.css";

/** Step 4: a ready-made stack for a connected cloud, or the team's own repository. */
export function StackStep({ onDone }: { onDone: () => void }) {
  const t = useTranslations("firstSteps.stack");
  const steps = useTranslations("firstSteps");
  const names = useTranslations("blueprints.starters");
  const accounts = useCloudAccounts(useWorkspaces().current?.slug).data ?? [];
  const stacks = useStacks().data ?? [];
  const { add, adding, error } = useStarter();
  const clouds = new Set<string>(accounts.map((a) => a.provider));
  const fits = (id: StarterId) => clouds.has(STARTERS[id].icon);
  const taken = new Set(stacks.map((s) => s.stack_name));
  const free = STARTER_IDS.filter((id) => !taken.has(id));
  // Only what can be deployed with what is connected; everything when nothing is yet.
  const shown = free.some(fits) ? free.filter(fits) : free;
  return (
    <>
      <div className={styles.choices}>
        {shown.map((id) => (
          <Card className={`${styles.choice} p-5`} key={id}>
            <CloudProviderIcon name={STARTERS[id].icon} provider={STARTERS[id].icon} size={24} />
            <strong>{names(`${id}.name`)}</strong>
            <p className="text-sm text-muted-foreground">{names(`${id}.text`)}</p>
            <Button disabled={adding} onClick={() => add(id, names(`${id}.text`))} size="sm" variant="outline">{t("use")}</Button>
          </Card>
        ))}
        <Card className={`${styles.choice} p-5`}>
          <strong>{t("own")}</strong>
          <p className="text-sm text-muted-foreground">{t("ownText")}</p>
          <Link className="sld-btn sld-btn-outline sld-btn-sm" href="/stacks/import">{t("ownAction")}</Link>
        </Card>
      </div>
      <FormError error={error} />
      {stacks.length ? <div><Button onClick={onDone} variant="cta">{steps("next")}</Button></div> : null}
    </>
  );
}

/** Step 5: any stack opens its deployment form; the plan comes before anything is created. */
export function DeployStep({ onBack }: { onBack: () => void }) {
  const t = useTranslations("firstSteps.deploy");
  const stacks = useStacks().data ?? [];
  if (!stacks.length) {
    return <Card className="flex flex-col items-start gap-3 p-6"><p className="m-0 text-sm">{t("noStack")}</p><Button onClick={onBack}>{t("pickStack")}</Button></Card>;
  }
  return (
    <div className={styles.choices}>
      {stacks.map((s) => (
        <Card className={`${styles.choice} p-5`} key={s.id}>
          <strong className="[overflow-wrap:anywhere]">{s.stack_name}</strong>
          <p className="text-sm text-muted-foreground">{s.description}</p>
          <Link className="sld-btn sld-btn-cta sld-btn-sm" href={deployHref(s.stack_name)}>{t("action")}</Link>
        </Card>
      ))}
    </div>
  );
}
