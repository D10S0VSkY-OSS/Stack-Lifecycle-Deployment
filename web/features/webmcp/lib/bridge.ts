/**
 * WebMCP as progressive enhancement: when the browser exposes `document.modelContext`
 * (or `navigator.modelContext`), the app offers its page tools to the in-browser agent.
 * Without the API nothing happens and nothing throws.
 */
import { sldTools, type BridgeDeps } from "./tools";

export type ToolResult = { content: { type: "text"; text: string }[] };

export type WebTool = {
  name: string;
  description: string;
  inputSchema: Record<string, unknown>;
  annotations?: { readOnlyHint?: boolean };
  execute: (input: Record<string, unknown>) => Promise<ToolResult>;
};

type Registration = { unregister?: () => void } | undefined | void;

/** The narrow part of the API we rely on; every method is feature-detected. */
export type ModelContextLike = {
  registerTool?: (tool: WebTool) => Registration;
  unregisterTool?: (name: string) => void;
};

type Host = { document?: unknown; navigator?: unknown };

export function findModelContext(host: Host = globalThis): ModelContextLike | null {
  const fromDocument = (host.document as { modelContext?: ModelContextLike } | undefined)
    ?.modelContext;
  const fromNavigator = (host.navigator as { modelContext?: ModelContextLike } | undefined)
    ?.modelContext;
  const context = fromDocument ?? fromNavigator;
  return typeof context?.registerTool === "function" ? context : null;
}

/** Registers the tools and returns the cleanup that unregisters them. */
export function registerSldTools(
  deps: BridgeDeps,
  context: ModelContextLike | null = findModelContext(),
): () => void {
  if (!context?.registerTool) return () => undefined;
  const registered = sldTools(deps).flatMap((tool) => {
    try {
      return [{ name: tool.name, handle: context.registerTool?.(tool) }];
    } catch {
      return [];
    }
  });
  return () => registered.forEach(({ name, handle }) => unregister(context, name, handle));
}

function unregister(context: ModelContextLike, name: string, handle: Registration) {
  try {
    if (handle && typeof handle.unregister === "function") handle.unregister();
    else context.unregisterTool?.(name);
  } catch {
    // The page is leaving or the agent already dropped the tool: nothing to undo.
  }
}
