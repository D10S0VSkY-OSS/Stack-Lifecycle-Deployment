import { pathKey } from "@/lib/path-id";
import { sld } from "@/lib/sld";
import { deployRuns, newIdempotencyKey } from "@/features/deployments/lib/runs-api";
import type { DeploymentV2 } from "@/features/deployments/lib/v2";
import type { Proposal } from "./proposal";

type Saved = { stack: { id: string; name: string }; branch: string; review_url: string };
export type Place = { project: string; environment: string };

/** Everything here runs with the person's own session: SLD records them, never Kiboop. */
export function createApi(ws: string) {
  const base = () => `/api/v2/workspaces/${pathKey(ws)}`;
  const send = <T>(method: string, path: string, body: unknown) =>
    sld<T>(`${base()}${path}`, { method, body: JSON.stringify(body) });
  const deployments = async (stack: string) =>
    (
      await sld<{ items: DeploymentV2[] }>(
        `${base()}/deployments?${new URLSearchParams({ stack })}`,
      )
    ).items;
  return {
    deployments,
    monorepo: () => sld<{ git_repo: string | null }>(`${base()}/stack-monorepo`),
    chooseMonorepo: (git_repo: string) => send("PUT", "/stack-monorepo", { git_repo }),
    files: async (proposal: Proposal) =>
      (
        await send<{ files: Record<string, string> }>(
          "POST",
          "/stack-compositions/previews",
          proposal.spec,
        )
      ).files,
    save: (proposal: Proposal, project: string) =>
      send<Saved>("POST", "/stack-compositions", { spec: proposal.spec, project }),
    /** A plan, never more: a new deployment starts with one, an old one gets another. */
    plan: async (proposal: Proposal, place: Place) => {
      const same = (await deployments(proposal.stack_name)).find(
        (d) => d.environment_id === place.environment,
      );
      if (same) return deployRuns(ws).run(same.id, "plans");
      return send("POST", "/deployments", {
        name: proposal.stack_name,
        stack: proposal.stack_name,
        project: place.project,
        environment: place.environment,
        plan_only: true,
      });
    },
    /** Only from a person's click. Their click is also the approval the stack asks for. */
    create: async (deploy: DeploymentV2) => {
      const runs = deployRuns(ws);
      if (deploy.requires_approval && !deploy.approved)
        await runs.approve(deploy.id, true, newIdempotencyKey());
      return runs.run(deploy.id, "applies");
    },
  };
}
export type CreateApi = ReturnType<typeof createApi>;
