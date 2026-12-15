"use client";

import { SearchX, Workflow } from "lucide-react";
import { useState } from "react";
import { Button, Select } from "@sld/ui";
import { EmptyState } from "@sld/ui/empty-state";
import { SearchField } from "@sld/ui/search-field";
import { useTranslations } from "@/lib/i18n-client";
import {
  filterWorkflows,
  lastRuns,
  listState,
  workflowProjects,
  type ListFilters,
  type ListedRun,
} from "../../lib/list-view";
import type { WorkflowDef } from "../../types";
import styles from "./list.module.css";
import { PageActions } from "./page-actions";
import { WorkflowCard } from "./workflow-card";

type Props = {
  workflows: WorkflowDef[];
  runs: ListedRun[];
  projectNames: Map<string, string>;
  onImport: () => void;
};

const NO_FILTERS: ListFilters = { query: "", project: "" };

function Toolbar({
  filters,
  projects,
  names,
  onChange,
}: {
  filters: ListFilters;
  projects: string[];
  names: Map<string, string>;
  onChange: (next: ListFilters) => void;
}) {
  const t = useTranslations("workflowList");
  return (
    <div className={styles.toolbar}>
      <SearchField
        label={t("search")}
        onChange={(e) => onChange({ ...filters, query: e.target.value })}
        placeholder={t("searchPlaceholder")}
        value={filters.query}
      />
      <Select
        aria-label={t("projectFilter")}
        className="sld-select-inline"
        onChange={(e) => onChange({ ...filters, project: e.target.value })}
        value={filters.project}
      >
        <option value="">{t("allProjects")}</option>
        {projects.map((p) => (
          <option key={p} value={p}>
            {names.get(p) ?? p}
          </option>
        ))}
      </Select>
    </div>
  );
}

/** No workflows yet (with both CTAs), or a filter with no hits (with a reset). */
function ListEmpty({
  state,
  onImport,
  onClear,
}: {
  state: "empty" | "noMatches";
  onImport: () => void;
  onClear: () => void;
}) {
  const t = useTranslations("workflowList");
  const views = {
    empty: (
      <EmptyState
        action={<PageActions onImport={onImport} />}
        icon={<Workflow size={28} />}
        text={t("emptyText")}
        title={t("emptyTitle")}
      />
    ),
    noMatches: (
      <EmptyState
        action={
          <Button onClick={onClear} size="sm" variant="outline">
            {t("clearFilters")}
          </Button>
        }
        icon={<SearchX size={28} />}
        text={t("noMatchesText")}
        title={t("noMatchesTitle")}
      />
    ),
  };
  return views[state];
}

/** The workspace's workflows as cards, with search, a project filter and both empty states. */
export function WorkflowList({ workflows, runs, projectNames, onImport }: Props) {
  const t = useTranslations("workflowList");
  const [filters, setFilters] = useState(NO_FILTERS);
  const shown = filterWorkflows(workflows, filters);
  const last = lastRuns(runs);
  const state = listState(workflows.length, shown.length);
  return (
    <section aria-labelledby="wf-list" className={styles.section}>
      <h2 className={styles.sectionTitle} id="wf-list">
        {t("listTitle")}
      </h2>
      {workflows.length ? (
        <Toolbar
          filters={filters}
          names={projectNames}
          onChange={setFilters}
          projects={workflowProjects(workflows)}
        />
      ) : null}
      {state !== "items" ? (
        <ListEmpty onClear={() => setFilters(NO_FILTERS)} onImport={onImport} state={state} />
      ) : (
        <ul className={styles.grid}>
          {shown.map((w) => (
            <WorkflowCard
              key={w.id}
              lastRun={last.get(w.id)}
              projectName={projectNames.get(w.squad) ?? w.squad}
              workflow={w}
            />
          ))}
        </ul>
      )}
    </section>
  );
}
