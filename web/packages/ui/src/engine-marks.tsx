import styles from "./engine-badge.module.css";
import { TechLogo } from "./tech-logos";

/* Terragrunt mark: docs/public/favicon.svg of github.com/gruntwork-io/terragrunt at
   a26c2a3f4283388af5acf28d49a85b5e1e1002e8, MIT (Copyright (c) 2016 Gruntwork, LLC).
   Unmodified shapes and colours; the outline takes the project's own light-theme
   navy or its dark-theme white (docs/src/assets/icons/terragrunt-icon.svg). The name
   and mark stay Gruntwork's trademarks, shown only to identify the technology. */
const TERRAGRUNT_FACES = [
  ["M64.2167 121.97V93.4241V64.8786L39.4267 50.6059L14.6367 36.3331V64.8786V93.4241L64.2167 121.97Z", "#fff"],
  ["M89.0067 107.697L113.797 93.4241L89.0067 79.1514L64.2167 93.4241V121.97L89.0067 107.697Z", "#87E0E1"],
  ["M64.2167 64.8786V93.4241L89.0067 79.1514L64.2167 64.8786Z", "#1B46DD"],
  ["M89.0067 50.6059L64.2167 64.8786L89.0067 79.1514L113.797 64.8786L89.0067 50.6059Z", "#B068E9"],
  ["M89.0067 22.0604L64.2167 7.7876L39.4267 22.0604L14.6367 36.3331L39.4267 50.6059L64.2167 36.3331L89.0067 50.6059L113.797 36.3331L89.0067 22.0604Z", "#F9DB4E"],
  ["M64.2167 64.8786L89.0067 50.6059L64.2167 36.3331L39.4267 50.6059L64.2167 64.8786Z", "#E94A5D"],
] as const;
const TERRAGRUNT_OUTLINE =
  "M64.2167 0.878418L119.797 32.8784V96.8784L64.2167 128.878L8.63672 96.8784V32.8784L64.2167 0.878418ZM113.797 36.3329L64.2167 7.78738L14.6367 36.3329V93.4239L64.2167 121.969L113.797 93.4239V36.3329Z";

function TerragruntLogo({ size }: { size: number }) {
  return (
    <svg aria-hidden height={size} viewBox="0 0 128 129" width={size}>
      <path className={styles.tgOutline} clipRule="evenodd" d={TERRAGRUNT_OUTLINE} fillRule="evenodd" />
      {TERRAGRUNT_FACES.map(([d, fill]) => (
        <path d={d} fill={fill} key={fill} />
      ))}
    </svg>
  );
}

/* CloudFormation and CDK: the AWS service icons the original SLD image gallery
   already ships (web/public/static/assets/img/gallery/AWS). */
const AWS_ICONS = {
  cloudformation: "/static/assets/img/gallery/AWS/Management%20%26%20Governance/AWS-CloudFormation.svg",
  cdk: "/static/assets/img/gallery/AWS/Developer%20Tools/AWS-Cloud-Development-Kit.svg",
} as const;

function AwsIcon({ src, size }: { src: string; size: number }) {
  return <img alt="" height={size} src={src} style={{ borderRadius: size / 6 }} width={size} />;
}

export const ENGINE_NAMES = {
  terraform: "Terraform",
  tofu: "OpenTofu",
  terragrunt: "Terragrunt",
  pulumi: "Pulumi",
  cloudformation: "CloudFormation",
  cdk: "CDK",
  ansible: "Ansible",
  helm: "Helm",
  kustomize: "Kustomize",
} as const;

export type EngineName = keyof typeof ENGINE_NAMES;

const MARKS: Record<EngineName, (size: number) => React.ReactNode> = {
  terraform: (size) => <TechLogo name="terraform" size={size} />,
  tofu: (size) => <TechLogo name="opentofu" size={size} />,
  terragrunt: (size) => <TerragruntLogo size={size} />,
  pulumi: (size) => <TechLogo name="pulumi" size={size} />,
  cloudformation: (size) => <AwsIcon size={size} src={AWS_ICONS.cloudformation} />,
  cdk: (size) => <AwsIcon size={size} src={AWS_ICONS.cdk} />,
  ansible: (size) => <TechLogo name="ansible" size={size} />,
  helm: (size) => <TechLogo name="helm" size={size} />,
  kustomize: (size) => <TechLogo name="kubernetes" size={size} />,
};

/** A stored engine as one of ours; unknown or empty reads as Terraform, the API default. */
export const knownEngine = (engine: string | null | undefined): EngineName =>
  engine && engine in ENGINE_NAMES ? (engine as EngineName) : "terraform";

/** The engine's mark alone, decorative: its name is always written next to it. The
 *  class carries the engine's ink, which the monograms and outlines draw with. */
export function EngineMark({ engine, size = 14 }: { engine: string | null | undefined; size?: number }) {
  const known = knownEngine(engine);
  return (
    <span aria-hidden className={`${styles.mark} ${styles[known]}`}>
      {MARKS[known](size)}
    </span>
  );
}
