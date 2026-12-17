"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { shortRepo } from "@/features/stacks/lib/git-import";
import { EngineTag } from "@/features/stacks/ui/engine-logo";
import { StackReadme } from "@/features/stacks/ui/stack-readme";
import type { StackRecord } from "@/features/stacks/types";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useTranslations } from "@/lib/i18n-client";
import { isApp } from "../lib/apps";
import { providerName, type Blueprint } from "../lib/catalogue";
import { isStarter, STARTERS, starterCode, starterStack, type StarterId } from "../lib/starters";
import { deployHref, useCatalogue, useStarter } from "../lib/use-catalogue";
import { AppActions } from "./app-actions";
import styles from "./blueprints.module.css";
import { Cover } from "./cover";

/** The repository as a link, when it is a web address; only https, never another scheme. */
function Repo({ url, text }: { url: string; text: string }) {
  if (!/^https:\/\//i.test(url)) return <>{text}</>;
  return <a href={url} rel="noreferrer" target="_blank">{text}</a>;
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return <div><dt>{label}</dt><dd>{children}</dd></div>;
}

function Facts({ item, stack }: { item: Blueprint; stack?: StackRecord }) {
  const t = useTranslations("blueprints");
  const info = useTranslations("stacks.info");
  const provider = providerName(item.name);
  const source = stack ?? (isStarter(item.name) ? { ...STARTERS[item.name], ...starterStack(item.name, "") } : undefined);
  if (!source) return null;
  return (
    <dl className={styles.facts}>
      {stack?.username ? <Fact label={info("owner")}>{stack.username}</Fact> : null}
      {provider ? <Fact label={t("facets.provider")}>{provider}</Fact> : null}
      <Fact label={info("engine")}><EngineTag iacType={source.iac_type} version={source.tf_version} /></Fact>
      <Fact label={info("repo")}><Repo text={shortRepo(source.git_repo)} url={source.git_repo} /></Fact>
      {source.project_path ? <Fact label={info("path")}>{source.project_path}</Fact> : null}
      {source.tags?.length ? <Fact label={info("tags")}>{source.tags.join(", ")}</Fact> : null}
    </dl>
  );
}

function StarterActions({ id, description }: { id: StarterId; description: string }) {
  const t = useTranslations("blueprints");
  const stacks = useTranslations("stacks.actions");
  const { add, adding, error } = useStarter();
  return (
    <>
      <div className={styles.actions}>
        <button
          aria-busy={adding}
          className={`sld-btn ${styles.pill} ${styles.primary}`}
          disabled={adding}
          onClick={() => add(id, description)}
          type="button"
        >
          {adding ? t("adding") : stacks("deploy")}
        </button>
        <a className={`sld-btn ${styles.pill}`} href={starterCode(id)} rel="noreferrer" target="_blank">{t("viewCode")}</a>
      </div>
      {error ? (
        <p className={styles.error} role="alert">
          {t("addFailed")} <span className="text-xs">({error.message})</span>
        </p>
      ) : null}
    </>
  );
}

function StackActions({ stack }: { stack: StackRecord }) {
  const t = useTranslations("blueprints");
  const stacks = useTranslations("stacks.actions");
  const deploys = usePermissions()({ permission: "deployments:write" });
  return (
    <div className={styles.actions}>
      {deploys ? (
        <Link className={`sld-btn ${styles.pill} ${styles.primary}`} href={deployHref(stack.stack_name)}>{stacks("deploy")}</Link>
      ) : null}
      <Link className={`sld-btn ${styles.pill}`} href={`/stacks/${String(stack.id)}`}>{t("viewStack")}</Link>
    </div>
  );
}

/** One blueprint: what it is, its cover and facts, and the button that deploys it. */
export function BlueprintDetail({ name }: { name: string }) {
  const t = useTranslations("blueprints");
  const { items, stacks, isLoading } = useCatalogue();
  const item = items.find((i) => i.name === name && i.source !== "workflow");
  const stack = stacks.find((s) => s.stack_name === name);
  const creates = isApp(name) ? t("appCreates") : isStarter(name) ? t(`starters.${name}.creates`) : "";
  if (isLoading) return <div className="flex h-64 items-center justify-center"><BrandSpinner size={40} /></div>;
  const back = <Link className={styles.back} href="/blueprints"><ArrowLeft aria-hidden size={16} />{t("title")}</Link>;
  if (!item) return <div>{back}<p className="text-muted-foreground">{t("notFound")}</p></div>;
  return (
    <article className={styles.detail}>
      <header>
        {back}
        <h1 className={styles.title}>{item.title}</h1>
        {item.description ? <p className={styles.lead}>{item.description}</p> : null}
        {stack ? <StackActions stack={stack} /> : isStarter(name) ? <StarterActions description={item.description} id={name} /> : isApp(name) ? <AppActions id={name} /> : null}
      </header>
      <div className="flex min-w-0 flex-col gap-6">
        <Cover item={item} large />
        {stack ? <StackReadme stackId={stack.id} /> : creates ? (
          <section className={styles.body}>
            <h2>{t("creates")}</h2>
            <ul>{creates.split("\n").map((line) => <li key={line}>{line}</li>)}</ul>
            <p className="m-0 text-muted-foreground">{t("bills")}</p>
          </section>
        ) : null}
      </div>
      <Facts item={item} stack={stack} />
    </article>
  );
}
