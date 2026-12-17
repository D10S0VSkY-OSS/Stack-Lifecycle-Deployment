"use client";

import { Check } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { AmbientBackground, Button, Card } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { ModelConnectionCard } from "@/features/assistant/ui/model-connection-card";
import { useLook } from "@/features/assistant/lib/use-look";
import { useDeployments } from "@/features/deployments/lib/use-deployments";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useTranslations } from "@/lib/i18n-client";
import { nextStep, pending, STEPS, type Done, type Step } from "../lib/steps";
import { useFirstSteps } from "../lib/use-first-steps";
import { CloudCards } from "./cloud-cards";
import { DeployStep, StackStep } from "./deploy-steps";
import { FirstProjectForm } from "./first-project-form";
import { GitForm } from "./git-form";
import { KiboopSays } from "./kiboop-says";
import styles from "./first-steps.module.css";

function Stepper({ done, current, onPick }: { done: Done; current: Step; onPick: (step: Step) => void }) {
  const t = useTranslations("firstSteps");
  return (
    <ol className={styles.steps}>
      {STEPS.map((step, index) => (
        <li key={step}>
          <button
            aria-current={step === current ? "step" : undefined}
            className={styles.step}
            data-done={done[step] || undefined}
            onClick={() => onPick(step)}
            type="button"
          >
            <span className={styles.number}>{done[step] ? <Check aria-hidden size={14} /> : index + 1}</span>
            <span>
              {t(`steps.${step}.label`)}
              {done[step] ? <span className="sr-only"> · {t("done")}</span> : null}
            </span>
          </button>
        </li>
      ))}
    </ol>
  );
}

/** The Kiboop asks for the model it thinks with; optional, and never asked twice. */
function ModelOffer() {
  const t = useTranslations("firstSteps");
  const common = useTranslations("common");
  const [open, setOpen] = useState(false);
  return (
    <>
      <div><Button onClick={() => setOpen(true)} size="sm" variant="outline">{t("model")}</Button></div>
      <Dialog closeLabel={common("close")} onClose={() => setOpen(false)} open={open} title={t("modelTitle")}>
        {open ? <ModelConnectionCard /> : null}
      </Dialog>
    </>
  );
}

function StepBody({ step, done, onNext, onPick }: { step: Step; done: Done; onNext: () => void; onPick: (step: Step) => void }) {
  switch (step) {
    case "project": return <FirstProjectForm onDone={onNext} />;
    case "git": return <GitForm connected={done.git} onDone={onNext} />;
    case "cloud": return <CloudCards onDone={onNext} ready={done.cloud} />;
    case "stack": return <StackStep onDone={onNext} />;
    case "deploy": return <DeployStep onBack={() => onPick("stack")} />;
  }
}

/** Five steps from an empty workspace to a first deployment. What exists is marked done. */
export function FirstSteps() {
  const t = useTranslations("firstSteps");
  const done = useFirstSteps();
  const avatar = useLook().avatar;
  const [skipped, setSkipped] = useState<ReadonlySet<Step>>(new Set());
  const [picked, setPicked] = useState<Step | null>(null);
  if (!done) return <div className="flex min-h-svh items-center justify-center"><BrandSpinner size={40} /></div>;
  const step = picked ?? nextStep(done, skipped);
  const next = () => {
    const past = new Set([...skipped, step]);
    setSkipped(past);
    setPicked(nextStep(done, past));
  };
  return (
    <AmbientBackground className="min-h-svh bg-background p-6">
      <main className={styles.main}>
        <KiboopSays avatar={avatar} text={t(`steps.${step}.text`)} title={t(`steps.${step}.title`)}>
          <ModelOffer />
        </KiboopSays>
        <Stepper current={step} done={done} onPick={setPicked} />
        <StepBody done={done} key={step} onNext={next} onPick={setPicked} step={step} />
        <Link className="self-center text-sm text-muted-foreground" href="/">{t("later")}</Link>
      </main>
    </AmbientBackground>
  );
}

const HIDDEN = "sld-first-steps-hidden";

/** On the overview until the first deployment: how many steps are left. Can be hidden. */
export function FirstStepsReminder() {
  const can = usePermissions();
  const ws = useWorkspaces().current?.slug;
  const deployments = useDeployments(false).data;
  const [hidden, setHidden] = useState(() => typeof window !== "undefined" && localStorage.getItem(HIDDEN) !== null);
  const hide = () => {
    localStorage.setItem(HIDDEN, "1");
    setHidden(true);
  };
  const starts = can({ permission: "deployments:write" }) && can({ permission: "cloud-accounts:write", workspace: true });
  if (hidden || !ws || !deployments || deployments.length || !starts) return null;
  return <Reminder onHide={hide} />;
}

function Reminder({ onHide }: { onHide: () => void }) {
  const t = useTranslations("firstSteps");
  const done = useFirstSteps();
  if (!done) return null;
  return (
    <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
      <p className="m-0 text-sm font-medium">{t("reminder", { count: pending(done) })}</p>
      <div className="flex gap-2">
        <Link className="sld-btn sld-btn-cta sld-btn-sm" href="/onboarding/start">{t("continue")}</Link>
        <Button onClick={onHide} size="sm" variant="ghost">{t("hide")}</Button>
      </div>
    </Card>
  );
}
