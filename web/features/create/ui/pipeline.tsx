"use client";

import { Button, Input } from "@sld/ui";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Check, Circle, Hand, LoaderCircle, X } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { costLabel } from "@/features/deployments/lib/cost-label";
import { FormField } from "@/features/deployments/ui/form-field";
import { PlaceFields } from "@/features/deployments/ui/place-fields";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useIntlTag, useTranslations } from "@/lib/i18n-client";
import { planSummary, type Proposal } from "../lib/proposal";
import { STEPS, stepStates, type StepKey, type StepState } from "../lib/steps";
import { MonorepoForm } from "./monorepo-form";
import styles from "./pipeline.module.css";
import { useCreation, type Creation } from "./use-creation";

const MARKS: Record<StepState, ReactNode> = {
  done: <Check aria-hidden size={16} />,
  running: <LoaderCircle aria-hidden size={16} />,
  waiting: <Hand aria-hidden size={15} />,
  failed: <X aria-hidden size={16} />,
  todo: <Circle aria-hidden size={8} />,
};

type Ask = (text: string) => void;
type PartProps = { creation: Creation; proposal: Proposal };

/** One box per value Kiboop left for the person. */
function Values({ creation }: { creation: Creation }) {
  const t = useTranslations("create.review");
  if (creation.empty.length === 0) return null;
  return (
    <div className={styles.actions}>
      {creation.empty.map(({ name, label, optional }) => (
        <FormField className="min-w-64 flex-1" id={`create-${name}`} key={name} label={label}>
          <Input
            autoComplete="off"
            id={`create-${name}`}
            onChange={(e) => creation.type(name, e.target.value)}
            placeholder={optional ? t("accountProject") : undefined}
            required={!optional}
            value={creation.values[name] ?? ""}
          />
        </FormField>
      ))}
    </div>
  );
}

/** The design: what it needs from the person before it can go on. */
function Review({ creation, proposal }: PartProps) {
  const t = useTranslations("create");
  const { place, placed, filled, monorepo, monorepoKnown, start } = creation;
  if (monorepoKnown && !monorepo) {
    return (
      <>
        <p className={styles.note}>{t("repo.missing")}</p>
        <MonorepoForm />
      </>
    );
  }
  return (
    <>
      {!proposal.official && <p className={styles.note}>{t("review.notOfficial")}</p>}
      <Values creation={creation} />
      <div className={styles.actions}>
        <PlaceFields
          environment={place.environment}
          errors={{}}
          onChange={place.pick}
          squad={place.project}
        />
        <Button disabled={!placed || !filled || !monorepo} onClick={start}>
          {t("review.go")}
        </Button>
      </div>
      <p className={styles.note}>{t("review.safe")}</p>
    </>
  );
}

function useMoney() {
  const locale = useIntlTag();
  return (amount: number, currency: string) =>
    new Intl.NumberFormat(locale, { style: "currency", currency, maximumFractionDigits: 0 }).format(
      amount,
    );
}

/** What the plan says, in figures anyone reads. */
function Changes({ creation }: { creation: Creation }) {
  const t = useTranslations("create.changes");
  const money = useMoney();
  const plan = planSummary(creation.log);
  const cost = costLabel(creation.deploy?.cost);
  if (!plan) return null;
  const nothing = plan.add + plan.change + plan.destroy === 0;
  return (
    <p className={styles.figure}>
      {nothing ? t("none") : t("add", { count: plan.add })}
      {plan.change > 0 && ` · ${t("change", { count: plan.change })}`}
      {plan.destroy > 0 && (
        <span className={styles.danger}> · {t("destroy", { count: plan.destroy })}</span>
      )}
      {" · "}
      {cost.kind === "amount"
        ? t("cost", { amount: money(cost.monthly, cost.currency) })
        : t(cost.kind === "usage" ? "usage" : "noCost")}
    </p>
  );
}

/** The decision. Nothing reaches it but a click of a person who may take it. */
function Approve({ creation }: { creation: Creation }) {
  const t = useTranslations("create.approve");
  const can = usePermissions();
  const { api, deploy, refresh } = creation;
  const go = useMutation({ mutationFn: () => api.create(deploy!), onSuccess: refresh });
  if (!deploy) return null;
  const mayApprove =
    deploy.approved || !deploy.requires_approval || can({ permission: "deployments:approve" });
  if (!mayApprove || !can({ permission: "deployments:apply" }))
    return <p className={styles.note}>{t("someoneElse")}</p>;
  return (
    <>
      <p className={styles.note}>
        {t("where", {
          name: deploy.name,
          project: deploy.project,
          environment: deploy.environment ?? "",
        })}
      </p>
      <div className={styles.actions}>
        <Button disabled={go.isPending} onClick={() => go.mutate()}>
          {t("create")}
        </Button>
        <Link className="text-sm underline" href={`/deploys/${deploy.id}`}>
          {t("open")}
        </Link>
      </div>
      {go.error && <p role="alert">{go.error.message}</p>}
    </>
  );
}

function Failure({ creation, ask }: { creation: Creation; ask?: Ask }) {
  const t = useTranslations("create.failed");
  const { job, deploy, start, status, place } = creation;
  const saving = status !== "sent";
  return (
    <>
      <p role="alert" className={styles.figure}>
        {saving && job?.error ? job.error : t("run")}
      </p>
      <div className={styles.actions}>
        {saving && (
          <Button disabled={!place.project} onClick={start} size="sm" variant="outline">
            {t("retry")}
          </Button>
        )}
        {ask && deploy && !saving && (
          <Button
            onClick={() => ask(t("askPrompt", { name: deploy.name, task: deploy.task_id ?? "" }))}
            size="sm"
            variant="outline"
          >
            {t("ask")}
          </Button>
        )}
        {ask && saving && job?.error && (
          <Button
            onClick={() => ask(t("askSavePrompt", { reason: job.error ?? "" }))}
            size="sm"
            variant="ghost"
          >
            {t("ask")}
          </Button>
        )}
      </div>
    </>
  );
}

/** The technical side, one click away and never in the way. */
function Details({ creation, proposal }: PartProps) {
  const t = useTranslations("create.details");
  const [open, setOpen] = useState(false);
  const files = useQuery({
    queryKey: ["create-files", proposal.stack_name, JSON.stringify(proposal.spec)],
    queryFn: () => creation.api.files(proposal),
    enabled: open,
    staleTime: Infinity,
  });
  return (
    <details className={styles.details} onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>{t("title")}</summary>
      <ul>
        {proposal.modules.map((m) => (
          <li key={m.id}>{`${m.source} ${m.version}`}</li>
        ))}
      </ul>
      {files.error && <p role="alert">{files.error.message}</p>}
      {files.data && (
        <pre className={styles.code}>
          {Object.entries(files.data)
            .map(([path, text]) => `# ── ${path}\n${text}`)
            .join("\n\n")}
        </pre>
      )}
      {creation.log && <pre className={styles.code}>{creation.log}</pre>}
    </details>
  );
}

/** From what was asked to what is running, one plain step at a time. */
export function Pipeline({ proposal, ask }: { proposal: Proposal; ask?: Ask }) {
  const t = useTranslations("create");
  const creation = useCreation(proposal);
  const { status, job, stage, deploy } = creation;
  const states = stepStates({ status, failed: Boolean(job?.error), stage, action: deploy?.action });
  const extra: Partial<Record<StepKey, ReactNode>> = {
    pieces: (
      <ul className={styles.pieces}>
        {proposal.modules.map((m) => (
          <li key={m.id}>
            {m.purpose || m.id}
            {m.official && ` · ${t("official")}`}
          </li>
        ))}
      </ul>
    ),
    design: states.design === "waiting" && <Review creation={creation} proposal={proposal} />,
    save: job?.reviewUrl && (
      <a className="text-sm underline" href={job.reviewUrl} rel="noreferrer" target="_blank">
        {t("seeChange")}
      </a>
    ),
    plan: status === "sent" && deploy?.action?.toLowerCase() === "plan" && (
      <Changes creation={creation} />
    ),
    approve: states.approve === "waiting" && <Approve creation={creation} />,
    create: states.create === "done" && deploy && (
      <Link className="text-sm underline" href={`/deploys/${deploy.id}`}>
        {t("openResult")}
      </Link>
    ),
  };
  return (
    <section aria-label={t("progress")} className={styles.pipeline}>
      <p className={styles.title}>{proposal.spec.summary || proposal.stack_name}</p>
      <ol className={styles.steps}>
        {STEPS.map((key) => (
          <li className={styles.step} data-state={states[key]} key={key}>
            <span className={styles.mark}>{MARKS[states[key]]}</span>
            <div
              aria-live={states[key] === "running" ? "polite" : undefined}
              className={styles.body}
            >
              <p className={styles.name}>
                {t(`steps.${key}.${states[key] === "done" ? "done" : "now"}`)}
                <span className="sld-visually-hidden">{` (${t(`states.${states[key]}`)})`}</span>
              </p>
              {extra[key]}
              {states[key] === "failed" && <Failure ask={ask} creation={creation} />}
            </div>
          </li>
        ))}
      </ol>
      <Details creation={creation} proposal={proposal} />
    </section>
  );
}
