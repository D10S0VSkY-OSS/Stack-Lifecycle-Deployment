import { Bot, CalendarCheck, Coins } from "lucide-react";
import { TechLogo, type TechLogoName } from "@sld/ui/tech-logos";

/** Product names: proper nouns, the same in every language. */
export const INTEGRATION_NAMES: Record<string, string> = {
  github: "GitHub",
  gitlab: "GitLab",
  jira: "Jira",
  monday: "monday.com",
  grafana: "Grafana",
  c3x: "C3X",
  agent: "Agent",
};

const BRANDED: ReadonlySet<string> = new Set(["github", "gitlab", "jira", "grafana"]);
const GENERIC = { monday: CalendarCheck, c3x: Coins, agent: Bot } as const;

/** The product's mark, decorative: its name is always written next to it. */
export function IntegrationMark({ provider, size = 16 }: { provider: string; size?: number }) {
  if (BRANDED.has(provider)) return <TechLogo name={provider as TechLogoName} size={size} />;
  const Icon = GENERIC[provider as keyof typeof GENERIC] ?? Bot;
  return <Icon aria-hidden size={size} strokeWidth={1.75} />;
}
