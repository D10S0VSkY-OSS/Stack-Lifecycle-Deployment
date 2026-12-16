"use client";

import Link from "next/link";
import { BrandMark } from "@sld/ui/brand";
import { useTranslations } from "@/lib/i18n-client";
import { LandingMore } from "./landing-more";
import { Heading, Item } from "./landing-parts";
import { Capabilities, SupportMatrix } from "./landing-support";
import { LoopVideo } from "./loop-video";
import styles from "./landing.module.css";

const MEDIA = "/landing/";
const NAV = ["what", "agentic", "connect", "quickstart", "docs"] as const;
const PILLARS = ["workspaces", "roles", "lifecycle"] as const;
const AGENT = ["plan", "act", "explain", "mcp"] as const;
const ROLES = ["devops", "cyber", "finops"] as const;

type T = ReturnType<typeof useTranslations>;

/** The public landing page: editorial, greyscale, before signing in. */
export function Landing() {
  const t = useTranslations("landing");
  return (
    <div className={styles.page} id="top">
      <Header t={t} />
      <main>
        <Hero t={t} />
        <What t={t} />
        <Capabilities t={t} />
        <Agentic t={t} />
        <LandingMore t={t} />
      </main>
    </div>
  );
}

function Header({ t }: { t: T }) {
  return (
    <header className={styles.header}>
      <a className={styles.brand} href="#top">
        <BrandMark size={26} />
        <span><strong>Stack Lifecycle Deployment</strong><small>kiboUp</small></span>
      </a>
      <nav aria-label={t("nav.label")} className={styles.nav}>
        {NAV.map((id) => <a href={`#${id}`} key={id}>{t(`nav.${id}`)}</a>)}
      </nav>
      <Link className={styles.signIn} href="/auth/login">{t("nav.signIn")}</Link>
    </header>
  );
}

function Hero({ t }: { t: T }) {
  return (
    <section aria-labelledby="hero-title" className={styles.hero}>
      <LoopVideo className={styles.heroMedia} label={t("hero.video")}
        poster={`${MEDIA}overview.jpg`} src={`${MEDIA}overview.webm`} />
      <div className={styles.heroText}>
        <p className={styles.kicker}>{t("hero.kicker")}</p>
        <h1 id="hero-title">{t("hero.title")}</h1>
        <p className={styles.lead}>{t("hero.lead")}</p>
        <div className={styles.ctas}>
          <Link className={styles.ctaSolid} href="/auth/login">{t("hero.signIn")}</Link>
          <a className={styles.ctaLine} href="#quickstart">{t("hero.quickstart")}</a>
        </div>
      </div>
    </section>
  );
}

function What({ t }: { t: T }) {
  return (
    <section aria-labelledby="what-title" className={styles.section} id="what">
      <Heading id="what-title" kicker={t("what.kicker")} title={t("what.title")} />
      <p className={styles.lead}>{t("what.lead")}</p>
      <SupportMatrix t={t} />
      <div className={styles.columns}>
        {PILLARS.map((id) => <Item body={t(`what.${id}.body`)} key={id} title={t(`what.${id}.title`)} />)}
      </div>
      <figure className={styles.bleed}>
        {/* eslint-disable-next-line @next/next/no-img-element -- static screenshot, sized below */}
        <img alt={t("what.shot")} height={900} loading="lazy" src={`${MEDIA}deploys.jpg`} width={1440} />
      </figure>
    </section>
  );
}

function Agentic({ t }: { t: T }) {
  return (
    <section aria-labelledby="agentic-title" className={`${styles.section} ${styles.dark}`} id="agentic">
      <Heading id="agentic-title" kicker={t("agentic.kicker")} title={t("agentic.title")} />
      <p className={styles.lead}>{t("agentic.lead")}</p>
      <div className={styles.split}>
        <LoopVideo className={styles.clip} label={t("agentic.video")}
          poster={`${MEDIA}assistant.jpg`} src={`${MEDIA}assistant.webm`} />
        <ol className={styles.steps}>
          {AGENT.map((id) => <li key={id}><Item body={t(`agentic.${id}.body`)} title={t(`agentic.${id}.title`)} /></li>)}
        </ol>
      </div>
      <p className={styles.label}>{t("agentic.rolesLabel")}</p>
      <div className={styles.columns}>
        {ROLES.map((id) => <Item body={t(`agentic.roles.${id}.body`)} key={id} title={t(`agentic.roles.${id}.title`)} />)}
      </div>
    </section>
  );
}
