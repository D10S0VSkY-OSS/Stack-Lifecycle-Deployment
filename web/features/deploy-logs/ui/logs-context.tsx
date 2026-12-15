"use client";

import { createContext, useContext, useMemo, useState, type ReactNode } from "react";

/** A deployment's task log, or a pod's container log in a cluster. */
export type DeployTarget = { id: number; name: string };
export type PodTarget = {
  name: string;
  pod: { clusterId: string; namespace: string; name: string; containers: string[] };
  /** The pod console instead of its log. */
  console?: boolean;
};
export type LogTarget = DeployTarget | PodTarget;

type LogsApi = {
  open: boolean;
  /** What streams in the panel; null shows the recent deployments. */
  target: LogTarget | null;
  show: (target: LogTarget) => void;
  showList: () => void;
  toggle: () => void;
  close: () => void;
};

const LogsContext = createContext<LogsApi | null>(null);

/** Holds what the right-hand logs panel shows, for every page of the app. */
export function LogsProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const [target, setTarget] = useState<LogTarget | null>(null);
  const api = useMemo<LogsApi>(
    () => ({
      open,
      target,
      show: (next) => (setTarget(next), setOpen(true)),
      showList: () => setTarget(null),
      toggle: () => setOpen((value) => !value),
      close: () => setOpen(false),
    }),
    [open, target],
  );
  return <LogsContext.Provider value={api}>{children}</LogsContext.Provider>;
}

/** The panel's controls, or null outside the app shell (e.g. in an isolated test). */
export function useLogsPanel(): LogsApi | null {
  return useContext(LogsContext);
}
