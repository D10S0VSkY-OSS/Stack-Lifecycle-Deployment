import { CopyValue } from "@/features/shell/ui/copy-value";
import { Card } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { StackRecord } from "../types";
import { EngineTag } from "./engine-logo";

function Item({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="m-0 break-all">{children}</dd>
    </div>
  );
}

/** Read-only facts about a stack. */
export function StackSummary({ stack }: { stack: StackRecord }) {
  const t = useTranslations("stacks.info");
  return (
    <Card className="p-5 text-sm">
      <p className="mb-3">{stack.description}</p>
      <dl className="m-0 grid grid-cols-2 gap-x-8 gap-y-2 lg:grid-cols-4">
        <Item label={t("repo")}><CopyValue value={stack.git_repo} /></Item>
        <Item label={t("branch")}>{stack.branch}</Item>
        <Item label={t("path")}>{stack.project_path || "—"}</Item>
        <Item label={t("engine")}><EngineTag iacType={stack.iac_type} version={stack.tf_version} /></Item>
        <Item label={t("squads")}>{stack.squad_access.includes("*") ? t("allSquads") : stack.squad_access.join(", ")}</Item>
        <Item label={t("approval")}>{stack.requires_admin_approval ? t("approvalOn") : t("approvalOff")}</Item>
        <Item label={t("owner")}>{stack.username ?? "—"}</Item>
        <Item label={t("tags")}>{(stack.tags ?? []).join(", ") || t("noTags")}</Item>
      </dl>
    </Card>
  );
}
