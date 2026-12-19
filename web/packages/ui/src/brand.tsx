import type { ReactNode } from "react";
import { AwsLogo, AzureLogo, GcpLogo } from "./provider-logos";
import { TECH_LOGOS, TechLogo } from "./tech-logos";
import {
  Activity,
  CalendarClock,
  Layers,
  LayoutDashboard,
  ListChecks,
  PiggyBank,
  Plug,
  Rocket,
  Sparkles,
  Server,
  ScanSearch,
  Scale,
  ServerCog,
  ShieldCheck,
  ArrowRight,
  BookOpen,
  Cable,
  Boxes,
  FileText,
  History,
  KeyRound,
  LayoutGrid,
  MessageSquarePlus,
  RefreshCw,
  Search,
  Settings,
  Users,
  Workflow,
  Zap,
  SlidersHorizontal,
  UserCog,
  LifeBuoy,
  type LucideIcon,
} from "lucide-react";

/** SLD logo: three stacked layers in the text colour (black on light, white on dark).
 *  `className` lets the spinner animate each layer. */
export function BrandMark({ size = 24, className }: { size?: number; className?: string }) {
  return (
    <svg aria-hidden className={className} height={size} viewBox="0 0 24 24" width={size}>
      <path d="M12 2 22 7 12 12 2 7z" fill="currentColor" />
      <path d="M2 12l10 5 10-5" fill="none" stroke="currentColor" strokeLinejoin="round" strokeWidth="2.2" />
      <path d="M2 17l10 5 10-5" fill="none" stroke="currentColor" strokeLinejoin="round" strokeWidth="2.2" />
    </svg>
  );
}

/** Loading indicator: the logo's layers settle onto the stack one after another.
 *  Apps pass `label` in their language; the English default is only a fallback. */
export function BrandSpinner({ size = 24, label = "Loading…" }: { size?: number; label?: string }) {
  // An empty label makes it decorative, for when the text beside it already says what loads.
  const a11y = label ? { role: "status", "aria-label": label } : { "aria-hidden": true };
  return (
    <span className="sld-brand-spinner" style={{ width: size, height: size }} {...a11y}>
      <BrandMark size={size} />
    </span>
  );
}

export function BrandArrow({ size = 16, className }: { size?: number; className?: string }) {
  return <ArrowRight className={className} size={size} />;
}

type NavIcon = (props: { size?: number; strokeWidth?: number; "aria-hidden"?: boolean }) => ReactNode;

/** The Kubernetes wheel in the text colour, as the line icons around it. */
function KubernetesGlyph({ size = 18 }: { size?: number }) {
  return (
    <svg aria-hidden fill="currentColor" height={size} viewBox="0 0 24 24" width={size}>
      <path d={TECH_LOGOS.kubernetes.path} />
    </svg>
  );
}

const ICONS: Record<string, LucideIcon | NavIcon> = {
  apps: LayoutGrid,
  energy: Zap,
  library: BookOpen,
  forward: Workflow,
  refresh: RefreshCw,
  connectors: Cable,
  settings: Settings,
  search: Search,
  documents: FileText,
  "api-keys": KeyRound,
  users: Users,
  "chat-new": MessageSquarePlus,
  history: History,
  roles: ShieldCheck,
  config: SlidersHorizontal,
  account: UserCog,
  docs: LifeBuoy,
  overview: LayoutDashboard,
  deployments: Rocket,
  create: Sparkles,
  stacks: Layers,
  schedules: CalendarClock,
  providers: ServerCog,
  policies: Scale,
  scans: ScanSearch,
  finops: PiggyBank,
  integrations: Plug,
  clusters: KubernetesGlyph,
  tasks: ListChecks,
};

export function BrandIcon({ name, size = 18 }: { name: string; size?: number }) {
  const Icon = ICONS[name] ?? Activity;
  return <Icon aria-hidden size={size} strokeWidth={1.75} />;
}

export type CloudProvider = "aws" | "gcp" | "azure" | "custom" | "ssh" | "kubernetes" | "vsphere";

/** Stacks are named after their provider: aws_vpc, gcp_bucket, azure_vnet, custom_x. */
export function cloudProviderFromName(name: string): CloudProvider {
  const prefix = name.toLowerCase().split("_")[0];
  return (["aws", "gcp", "azure"] as const).find((p) => p === prefix) ?? "custom";
}

const LOGOS: Record<CloudProvider, (props: { size?: number }) => ReactNode> = {
  aws: AwsLogo,
  gcp: GcpLogo,
  azure: AzureLogo,
  custom: ({ size }) => <Boxes size={size} strokeWidth={1.75} />,
  ssh: ({ size }) => <Server size={size} strokeWidth={1.75} />,
  kubernetes: ({ size }) => <TechLogo name="kubernetes" size={size} />,
  vsphere: ({ size }) => <TechLogo name="vmware" size={size} />,
};

type CloudProviderIconProps = {
  provider: string;
  /** The provider's readable name: written next to the logo, or its accessible name alone. */
  name: string;
  showName?: boolean;
  size?: number;
  className?: string;
};

/** The provider's real logo (a neutral box for custom ones), optionally with its name. */
export function CloudProviderIcon({ provider, name, showName, size = 18, className }: CloudProviderIconProps) {
  const key = (provider in LOGOS ? provider : "custom") as CloudProvider;
  const Logo = LOGOS[key];
  const a11y = showName ? {} : { role: "img", "aria-label": name, title: name };
  return (
    <span className={["sld-provider", className].filter(Boolean).join(" ")} data-provider={key} {...a11y}>
      <Logo size={size} />
      {showName ? <span>{name}</span> : null}
    </span>
  );
}
