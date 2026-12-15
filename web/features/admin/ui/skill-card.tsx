import { Card } from "@sld/ui";
import { Markdown } from "@sld/ui/markdown";
import { useTranslations } from "@/lib/i18n-client";
import { README_MD } from "../lib/skill-bundle";

const LINK = "sld-btn sld-btn-outline sld-btn-sm no-underline";

/** Claude skill + MCP config downloads (two files instead of the legacy zip). */
export function SkillCard() {
  const t = useTranslations("admin.skill");
  return (
    <Card className="flex flex-col gap-3 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">{t("title")}</h2>
      <p className="text-sm text-muted-foreground">{t("intro")}</p>
      <div className="flex flex-wrap gap-2">
        <a className={LINK} download href="/api/skill/skill">{t("downloadSkill")}</a>
        <a className={LINK} download href="/api/skill/mcp">{t("downloadMcp")}</a>
      </div>
      <details className="text-sm">
        <summary className="cursor-pointer">{t("readme")}</summary>
        <Markdown>{README_MD}</Markdown>
      </details>
    </Card>
  );
}
