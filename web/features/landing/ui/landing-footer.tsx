"use client";

import { DOCS_URL } from "@/lib/docs-url";
import type { useTranslations } from "@/lib/i18n-client";
import { KiboupMark } from "./kiboup-mark";
import styles from "./landing.module.css";

type T = ReturnType<typeof useTranslations>;

const CAPS = ["c1", "c2", "c3", "c4", "c5"] as const;
// The kiboUp suite: brand names stay untranslated; what each one does is in messages.
const PRODUCTS = [
  ["aura", "Aura", "https://aura.kiboup.com"],
  ["systemone", "SystemOne", "https://systemone.kiboup.com"],
  ["coin", "Coin", "https://coin.kiboup.com"],
  ["devportal", "DevPortal", "https://devportal.kiboup.com"],
  ["cyberdots", "Cyberdots", "https://cyberdots.kiboup.com"],
] as const;
const SECTIONS = ["what", "agentic", "connect", "quickstart", "docs"] as const;

/** Editorial footer: the kiboUp wordmark over the suite, each product with what it does. */
export function LandingFooter({ t }: { t: T }) {
  return (
    <footer className={styles.footer}>
      <p aria-hidden className={styles.wordmark}><KiboupMark />KiboUp</p>
      <nav aria-label={t("footer.label")} className={styles.footCols}>
        <div>
          <h3><a href="#top">kiboUp Cloudstack AI</a></h3>
          <ul>{SECTIONS.map((id) => <li key={id}><a href={id === "docs" ? DOCS_URL : `#${id}`}>{t(`nav.${id}`)}</a></li>)}</ul>
        </div>
        {PRODUCTS.map(([id, name, href]) => (
          <div key={id}>
            <h3><a href={href} rel="noopener noreferrer" target="_blank">{name}</a></h3>
            <ul>{CAPS.map((c) => <li key={c}>{t(`footer.products.${id}.${c}`)}</li>)}</ul>
          </div>
        ))}
      </nav>
      <div className={styles.footBase}>
        <p>{t("footer.tagline")}</p>
        <a href="#top">{t("footer.top")}</a>
      </div>
    </footer>
  );
}
