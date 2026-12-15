/** A stack as the API returns it (`StackResponse`). */
export interface StackRecord {
  id: number;
  stack_name: string;
  git_repo: string;
  branch: string;
  description: string;
  iac_type: string | null;
  tf_version: string;
  project_path: string | null;
  squad_access: string[];
  engine_options?: Record<string, unknown> | null;
  tags?: string[] | null;
  icon_path?: string | null;
  icon?: string | null;
  requires_admin_approval?: boolean | null;
  username?: string | null;
  task_id?: string;
  created_at?: string | null;
  updated_at?: string | null;
}

/** One terraform variable from `GET /variables/json?stack=`. */
export interface StackVariable {
  type?: string;
  default?: unknown;
  description?: string;
  sensitive?: boolean;
}

export type StackVariables = Record<string, StackVariable>;

export interface GitRepo {
  name: string;
  path: string;
  repo_url: string;
  default_branch: string;
}

export interface GitRepoListing {
  host: string;
  namespace: string;
  has_token: boolean;
  repos: GitRepo[];
}

export interface DiscoveredStack {
  path: string;
  name: string;
  iac_type: string;
}

export interface GitTree {
  repo_url: string;
  branch: string;
  has_token: boolean;
  stacks: DiscoveredStack[];
}

export interface Integration {
  id: number;
  name: string;
  provider: string;
  base_url?: string | null;
}
