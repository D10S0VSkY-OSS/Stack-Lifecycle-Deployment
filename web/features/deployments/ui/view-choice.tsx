"use client";

import { Button } from "@sld/ui";
import { SegmentedControl } from "@sld/ui/segmented";
import { useCloudView } from "@/features/workspaces/lib/use-cloud-view";
import { useTranslations } from "@/lib/i18n-client";

/** My own deployments view (saved for me only), and the way back to the workspace's. */
export function ViewChoice() {
  const t = useTranslations("clouds.view");
  const { view, mine, setMine } = useCloudView();
  return (
    <div className="flex flex-wrap items-center gap-2">
      <SegmentedControl
        label={t("mine")}
        onChange={(id) => setMine.mutate(id === "per_provider" ? "per_provider" : "unified")}
        options={[
          { id: "unified", label: t("unified") },
          { id: "per_provider", label: t("per_provider") },
        ]}
        value={view}
      />
      {mine && (
        <Button onClick={() => setMine.mutate(null)} size="sm" type="button" variant="ghost">
          {t("useWorkspace")}
        </Button>
      )}
      {setMine.isError && (
        <span className="text-xs text-destructive" role="alert">
          {t("failed")}
        </span>
      )}
    </div>
  );
}
