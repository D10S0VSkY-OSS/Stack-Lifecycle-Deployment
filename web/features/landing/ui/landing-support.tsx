"use client";

import type { ReactNode } from "react";
import { Activity, GitCompare, PiggyBank, ShieldCheck, Wallet, Workflow, type LucideIcon } from "lucide-react";
import { ENGINE_NAMES, EngineMark, type EngineName } from "@sld/ui/engine-badge";
import { AwsLogo, AzureLogo, GcpLogo } from "@sld/ui/provider-logos";
import { TechLogo } from "@sld/ui/tech-logos";
import type { useTranslations } from "@/lib/i18n-client";
import { Heading } from "./landing-parts";
import styles from "./landing.module.css";

type T = ReturnType<typeof useTranslations>;
type Mark = [name: string, logo: ReactNode];

const SIZE = 30;
const CLOUDS: Mark[] = [
  ["AWS", <AwsLogo key="aws" size={SIZE} />],
  ["Google Cloud", <GcpLogo key="gcp" size={SIZE} />],
  ["Azure", <AzureLogo key="azure" size={SIZE} />],
  ["Kubernetes", <TechLogo key="k8s" name="kubernetes" size={SIZE} />],
];
const IAC: Mark[] = (Object.keys(ENGINE_NAMES) as EngineName[]).map((engine) => [
  ENGINE_NAMES[engine], <EngineMark engine={engine} key={engine} size={SIZE} />,
]);
const GIT: Mark[] = [
  ["GitHub", <TechLogo key="github" name="github" size={SIZE} />],
  ["GitLab", <TechLogo key="gitlab" name="gitlab" size={SIZE} />],
];
const ROWS: [id: "clouds" | "iac" | "git", marks: Mark[]][] = [["clouds", CLOUDS], ["iac", IAC], ["git", GIT]];

const CAPABILITIES: [string, LucideIcon][] = [
  ["finops", PiggyBank], ["budget", Wallet], ["security", ShieldCheck],
  ["workflows", Workflow], ["live", Activity], ["drift", GitCompare],
];

/** Clouds, IaC engines and Git hosts supported, each in its own brand colour. */
export function SupportMatrix({ t }: { t: T }) {
  return (
    <dl className={styles.support}>
      {ROWS.map(([id, marks]) => (
        <div key={id}>
          <dt className={styles.label}>{t(`what.support.${id}`)}</dt>
          {marks.map(([name, logo]) => <dd key={name}>{logo}{name}</dd>)}
          {id === "clouds" ? <dd className={styles.more}>{t("what.support.any")}</dd> : null}
        </div>
      ))}
    </dl>
  );
}

/** What the platform does beyond deploying: costs, security, workflows, live runs, drift. */
export function Capabilities({ t }: { t: T }) {
  return (
    <section aria-labelledby="capabilities-title" className={styles.section}>
      <Heading id="capabilities-title" kicker={t("capabilities.kicker")} title={t("capabilities.title")} />
      <ul className={styles.capabilities}>
        {CAPABILITIES.map(([id, Icon]) => (
          <li key={id}>
            <Icon aria-hidden size={30} strokeWidth={1.25} />
            <h3>{t(`capabilities.${id}.title`)}</h3>
            <p>{t(`capabilities.${id}.body`)}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
