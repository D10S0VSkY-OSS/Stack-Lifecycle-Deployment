"use client";

import { Briefcase, Pill, RadioTower, ShoppingBag, Sparkles, Zap, type LucideIcon } from "lucide-react";
import { DOCS_URL } from "@/lib/docs-url";
import type { useTranslations } from "@/lib/i18n-client";
import { LandingFooter } from "./landing-footer";
import { Heading, Item } from "./landing-parts";
import { LoopVideo } from "./loop-video";
import { StackArt } from "./stack-art";
import styles from "./landing.module.css";

type T = ReturnType<typeof useTranslations>;

const SECTORS: [string, LucideIcon][] = [
  ["retail", ShoppingBag], ["energy", Zap], ["cosmetics", Sparkles],
  ["pharma", Pill], ["consulting", Briefcase], ["telecom", RadioTower],
];
const CONNECT = ["web", "api", "mcp", "cli"] as const;
const CONNECTORS = ["clouds", "git", "sso", "security", "finops", "ssh"] as const;
const STEPS = ["s1", "s2", "s3", "s4"] as const;
const REPO = "https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment";

// Examples only: commands are not translated.
const SNIPPETS: Partial<Record<(typeof CONNECT)[number], string>> = {
  api: `curl -X POST "$SLD_API/api/v2/workspaces/acme/deployments" \\
  -H "Authorization: Bearer $SLD_TOKEN" \\
  -H "Idempotency-Key: $(uuidgen)" \\
  -H "Content-Type: application/json" \\
  -d '{"name":"vpc-dev","stack":"aws-vpc",
       "project":"data","environment":"dev"}'`,
  cli: `export SLD_API_URL=https://cloudstack.example
export SLD_TOKEN=…
./sld-cli
> deployments
> ask why did vpc-dev fail?`,
};

/** Track record, ways in, connectors, quick start, docs and the footer. */
export function LandingMore({ t }: { t: T }) {
  return (
    <>
      <Trust t={t} />
      <Connect t={t} />
      <Connectors t={t} />
      <QuickStart t={t} />
      <Docs t={t} />
      <LandingFooter t={t} />
    </>
  );
}

function Trust({ t }: { t: T }) {
  return (
    <section aria-labelledby="trust-title" className={`${styles.section} ${styles.trust}`}>
      <StackArt className={styles.art} />
      <p className={styles.kicker}>{t("trust.kicker")}</p>
      <h2 className={styles.figure} id="trust-title">
        <span>{t("trust.figure")}</span> {t("trust.figureLabel")}
      </h2>
      <p className={styles.lead}>{t("trust.lead")}</p>
      <ul aria-label={t("trust.sectorsLabel")} className={styles.sectors}>
        {SECTORS.map(([id, Icon]) => (
          <li key={id}><Icon aria-hidden size={28} strokeWidth={1} />{t(`trust.sectors.${id}`)}</li>
        ))}
      </ul>
    </section>
  );
}

function Connect({ t }: { t: T }) {
  return (
    <section aria-labelledby="connect-title" className={styles.section} id="connect">
      <Heading id="connect-title" kicker={t("connect.kicker")} title={t("connect.title")} />
      <div className={styles.grid2}>
        {CONNECT.map((id) => (
          <div key={id}>
            <Item body={t(`connect.${id}.body`)} title={t(`connect.${id}.title`)} />
            {SNIPPETS[id] ? <pre className={styles.code}><code>{SNIPPETS[id]}</code></pre> : null}
          </div>
        ))}
      </div>
    </section>
  );
}

function Connectors({ t }: { t: T }) {
  return (
    <section aria-labelledby="connectors-title" className={`${styles.section} ${styles.dark}`}>
      <Heading id="connectors-title" kicker={t("connectors.kicker")} title={t("connectors.title")} />
      <div className={styles.columns}>
        {CONNECTORS.map((id) => <Item body={t(`connectors.${id}.body`)} key={id} title={t(`connectors.${id}.title`)} />)}
      </div>
    </section>
  );
}

function QuickStart({ t }: { t: T }) {
  return (
    <section aria-labelledby="quickstart-title" className={styles.section} id="quickstart">
      <Heading id="quickstart-title" kicker={t("quickstart.kicker")} title={t("quickstart.title")} />
      <div className={styles.split}>
        <ol className={styles.numbered}>
          {STEPS.map((id) => <li key={id}><Item body={t(`quickstart.${id}.body`)} title={t(`quickstart.${id}.title`)} /></li>)}
        </ol>
        <LoopVideo className={styles.clip} label={t("quickstart.s3.title")}
          poster="/landing/deploy.jpg" src="/landing/deploy.webm" />
      </div>
      <figure className={styles.bleed}>
        {/* eslint-disable-next-line @next/next/no-img-element -- static screenshot, sized below */}
        <img alt={t("media.stacks")} height={900} loading="lazy" src="/landing/stacks.jpg" width={1440} />
      </figure>
    </section>
  );
}

function Docs({ t }: { t: T }) {
  return (
    <section aria-labelledby="docs-title" className={styles.section} id="docs">
      <Heading id="docs-title" kicker={t("docs.kicker")} title={t("docs.title")} />
      <p className={styles.lead}>{t("docs.lead")}</p>
      <div className={styles.grid2}>
        <a className={styles.card} href={DOCS_URL} rel="noopener noreferrer" target="_blank">
          <Item body={t("docs.site.body")} title={t("docs.site.title")} />
        </a>
        <a className={styles.card} href={REPO} rel="noopener noreferrer" target="_blank">
          <Item body={t("docs.repo.body")} title={t("docs.repo.title")} />
        </a>
      </div>
    </section>
  );
}
