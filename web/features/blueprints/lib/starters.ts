/** Stacks this repository ships in `blueprints/`; their texts are `blueprints.starters.<id>`. */
const REPO = "https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment";

/** `service`: the gallery image of what it creates, drawn on its cover. */
const starter = (icon: string, iac_type: "terraform" | "helm", tf_version: string, service?: string) => ({
  icon,
  iac_type,
  tf_version,
  service: service ? `/static/assets/img/gallery/${service}.svg` : undefined,
});

export const STARTERS = {
  aws_static_site: starter("aws", "terraform", "1.6.5", "AWS/Networking-CDN/Amazon-CloudFront"),
  gcp_web_service: starter("gcp", "terraform", "1.6.5", "GCP/cloud_run"),
  k8s_web_app: starter("kubernetes", "helm", "4.3.0"),
  aws_private_bucket: starter("aws", "terraform", "1.6.5", "AWS/Storage/Amazon-Simple-Storage-Service-S3"),
  azure_storage: starter("azure", "terraform", "1.6.5", "Azure/Storage/Storage-Accounts"),
} as const;
export type StarterId = keyof typeof STARTERS;
export const STARTER_IDS = Object.keys(STARTERS) as StarterId[];
export const isStarter = (name: string): name is StarterId => Object.hasOwn(STARTERS, name);

/** Where its code can be read. */
export const starterCode = (id: StarterId) => `${REPO}/tree/master/blueprints/${id}`;

/** The stack a starter registers: its folder is its name, open to every project. */
export function starterStack(id: StarterId, description: string) {
  const { icon, iac_type, tf_version } = STARTERS[id];
  return {
    icon,
    iac_type,
    tf_version,
    stack_name: id,
    git_repo: REPO,
    branch: "master",
    project_path: `blueprints/${id}`,
    squad_access: ["*"],
    description,
    tags: ["blueprint"],
  };
}
