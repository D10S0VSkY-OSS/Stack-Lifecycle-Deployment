/** API shapes of the admin screens (roles, settings, integrations). */

export interface Role {
  id: number;
  key: string;
  label: string;
  description: string | null;
  capabilities: string[];
  builtin: boolean;
}

export interface SettingItem {
  key: string;
  category: string;
  label: string;
  /** Secrets are write-only: `value` is empty and `has_value` says if one is stored. */
  secret: boolean;
  has_value: boolean;
  value: string;
}

export interface Integration {
  id: number;
  name: string;
  provider: string;
  base_url: string | null;
  username: string | null;
  squad: string[];
  has_token: boolean;
  token: string;
}
