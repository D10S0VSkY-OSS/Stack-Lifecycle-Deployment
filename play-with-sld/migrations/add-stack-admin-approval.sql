-- Stack-level approval gate: deployments of a gated stack require an
-- Infrastructure-admin approval before any apply (plans stay free).
ALTER TABLE stacks ADD COLUMN IF NOT EXISTS requires_admin_approval BOOLEAN DEFAULT FALSE;
