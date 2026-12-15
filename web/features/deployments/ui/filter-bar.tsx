"use client";

import { AvatarStack } from "@sld/ui/avatar";
import { useMemberAvatar } from "@/features/members/lib/avatar";
import { Chip, SegmentedControl } from "@sld/ui/segmented";
import { Select } from "@sld/ui";
import { GitCompareArrows, ShieldAlert } from "lucide-react";
import { useMinimal } from "@/features/appearance/lib/use-painted-flavor";
import { useTranslations } from "@/lib/i18n-client";
import type { Deployment } from "@/lib/sld";
import { ENGINE_NAMES, EngineMark } from "@sld/ui/engine-badge";
import { Listbox } from "@sld/ui/listbox";
import { distinct } from "../lib/filters";
import { ENGINES } from "../lib/kinds";
import { STAGES } from "../lib/stage";
import type { useBoardFilters } from "./use-board-filters";
import { UpdatedAgo } from "./updated-ago";
import { FilterPanel } from "./filter-panel";
import styles from "./board.module.css";

type Props = {
  deploys: Deployment[];
  /** How many deployments the filters let through. */
  shown: number;
  updatedAt: number;
  state: ReturnType<typeof useBoardFilters>;
};

type ControlProps = Pick<Props, "deploys" | "state">;

/** Environment, squad, engine and state selects, and the drift and approval chips. */
function FilterControls({ deploys, state: { filters, set } }: ControlProps) {
  const t = useTranslations("deployments");
  const tc = useTranslations("clouds");
  const stageLabel = useTranslations("stages");
  const option = (value: string) => (
    <option key={value} value={value}>
      {value}
    </option>
  );
  return (
    <>
      <Select
        className="sld-select-inline"
        aria-label={t("envFilter")}
        onChange={(e) => set("env", e.target.value)}
        value={filters.env}
      >
        <option value="">{t("allEnvs")}</option>
        {distinct(deploys, (d) => d.environment).map(option)}
      </Select>
      <Select
        className="sld-select-inline"
        aria-label={t("squadFilter")}
        onChange={(e) => set("squad", e.target.value)}
        value={filters.squad}
      >
        <option value="">{t("allSquads")}</option>
        {distinct(deploys, (d) => d.squad).map(option)}
      </Select>
      <Listbox
        className="sld-select-inline"
        id="board-engine"
        label={tc("engineFilter")}
        onChange={(engine) => set("engine", engine)}
        options={[
          { value: "", label: tc("allEngines") },
          ...ENGINES.map((engine) => ({
            value: engine,
            label: ENGINE_NAMES[engine],
            icon: <EngineMark engine={engine} size={16} />,
          })),
        ]}
        value={filters.engine}
      />
      <Select
        className="sld-select-inline"
        aria-label={t("state")}
        onChange={(e) => set("status", e.target.value)}
        value={filters.status}
      >
        <option value="">{t("allStages")}</option>
        {STAGES.map((stage) => (
          <option key={stage} value={stage}>
            {stageLabel(stage).replaceAll("\u00AD", "")}
          </option>
        ))}
      </Select>
      <Chip
        icon={<GitCompareArrows aria-hidden size={14} />}
        onPressedChange={(on) => set("drift", on)}
        pressed={filters.drift}
      >
        {t("drift")}
      </Chip>
      <Chip
        icon={<ShieldAlert aria-hidden size={14} />}
        onPressedChange={(on) => set("approval", on)}
        pressed={filters.approval}
      >
        {t("approval")}
      </Chip>
    </>
  );
}

/** View switch, the filters (in a side panel on Minimal) and who is deploying. */
export function FilterBar({ deploys, shown, updatedAt, state }: Props) {
  const t = useTranslations("deployments");
  const avatarOf = useMemberAvatar();
  const { view, set } = state;
  const minimal = useMinimal();
  return (
    <div className={styles.filters}>
      <SegmentedControl
        label={t("views")}
        onChange={(id) => set("view", id === "list" ? "list" : "")}
        options={[
          { id: "board", label: t("board") },
          { id: "list", label: t("list") },
        ]}
        value={view}
      />
      {minimal ? (
        <FilterPanel shown={shown} state={state}>
          <FilterControls deploys={deploys} state={state} />
        </FilterPanel>
      ) : (
        <FilterControls deploys={deploys} state={state} />
      )}
      <span className={styles.who}>
        <AvatarStack
          label={t("people")}
          names={distinct(deploys, (d) => d.username)}
          srcOf={avatarOf}
        />
        <UpdatedAgo at={updatedAt} />
      </span>
    </div>
  );
}
