/** One managed resource of a deployment's state (like `terraform state list`). */
export interface StateResource {
  type: string;
  name: string;
  address: string;
  id: string;
  provider: string;
}

/** Generated HCL and reconcile result of a brownfield import. */
export interface GeneratedConfig {
  generated_config: string;
  reconciled: boolean;
  reconcile_detail: string;
}

/** GET /deployments/outputs: outputs of the deployments in a squad + environment. */
export interface ScopeOutputs {
  deploy_id: number;
  deploy_name: string;
  stack_name: string;
  outputs: Record<string, unknown>;
}

/** Deployment fields the list type in lib/sld does not declare. */
export interface DeploymentExtras {
  tags?: string[] | null;
  tf_version?: string | null;
  project_id?: string | null;
  environment_id?: string | null;
}
