import { pathId, pathKey } from "@/lib/path-id";
import { sld, sldAll, type ScheduleRun, type ScheduleV2 } from "@/lib/sld";

export interface ScheduleCreate {
  action: string;
  cron: string;
  timezone: string;
  deployment_id?: number;
  policy_id?: number;
  account_id?: number;
  provider?: string;
}

export type ScheduleChange = Partial<Pick<ScheduleV2, "cron" | "timezone" | "enabled">>;

/** Schedules of workspace `ws` in /api/v2: whoever creates or changes one runs it. */
export function schedulesApi(ws: string) {
  // Resolved per call: before the workspace loads, building the client must not throw.
  const base = () => `/api/v2/workspaces/${pathKey(ws)}/schedules`;
  const one = (id: string | number) => `${base()}/${pathId(id)}`;
  return {
    list: () => sldAll<ScheduleV2>(base()),
    create: (body: ScheduleCreate) => sld<ScheduleV2>(base(), { method: "POST", body: JSON.stringify(body) }),
    change: (id: string | number, body: ScheduleChange) =>
      sld<ScheduleV2>(one(id), { method: "PATCH", body: JSON.stringify(body) }),
    path: one,
    listPath: base,
    get: (id: string | number) => sld<ScheduleV2>(one(id)),
    runsPath: (id: string | number) => `${one(id)}/runs`,
    remove: (id: string | number) => sld(one(id), { method: "DELETE" }),
    runNow: (id: string | number) => sld<ScheduleRun>(`${one(id)}/runs`, { method: "POST" }),
  };
}
