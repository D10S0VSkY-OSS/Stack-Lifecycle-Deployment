import {
  Activity, Box, Container, Cpu, Database, Globe, HardDrive, ListOrdered, Network, Shield, Zap,
  type LucideIcon,
} from "lucide-react";
import { AwsLogo, AzureLogo, GcpLogo } from "@sld/ui/provider-logos";
import { TechLogo } from "@sld/ui/tech-logos";
import { galleryUrl, isGalleryPath } from "../lib/gallery";
import { iconOf, type StackIconKey } from "../lib/icons";
import { EngineLogo } from "./engine-logo";

const GENERIC: Partial<Record<StackIconKey, LucideIcon>> = {
  network: Network, database: Database, storage: HardDrive, compute: Cpu, queue: ListOrdered,
  security: Shield, monitoring: Activity, serverless: Zap, container: Container, globe: Globe, box: Box,
};
const CLOUDS: Partial<Record<StackIconKey, (props: { size?: number }) => React.ReactNode>> = {
  aws: AwsLogo, azure: AzureLogo, gcp: GcpLogo,
};
const BRANDS = ["kubernetes", "cloudflare", "digitalocean", "docker", "helm", "hetzner", "openstack"] as const;

/** One icon of the allowlist, decorative. */
export function IconGlyph({ icon, size = 18 }: { icon: StackIconKey; size?: number }) {
  const Cloud = CLOUDS[icon];
  if (Cloud) return <Cloud size={size} />;
  const brand = BRANDS.find((b) => b === icon);
  if (brand) return <TechLogo name={brand} size={size} />;
  const Generic = GENERIC[icon] ?? Box;
  return <Generic aria-hidden className="text-muted-foreground" size={size} strokeWidth={1.75} />;
}

/** A stack's icon: its gallery image, else the picked key, else its cloud from the name,
 *  else its engine's logo. */
export function StackIcon({ stack, size = 18 }: {
  stack: { icon?: string | null; icon_path?: string | null; stack_name: string; iac_type?: string | null };
  size?: number;
}) {
  const icon = iconOf(stack);
  const image = isGalleryPath(stack.icon_path) ? stack.icon_path : null;
  return (
    <span aria-hidden className="inline-flex shrink-0 items-center">
      {image ? <img alt="" height={size} src={galleryUrl(image)} width={size} /> : icon ? <IconGlyph icon={icon} size={size} /> : <EngineLogo iacType={stack.iac_type} size={size} />}
    </span>
  );
}
