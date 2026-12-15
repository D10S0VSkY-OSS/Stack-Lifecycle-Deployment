import dagre from "@dagrejs/dagre";
import type { NodeWhen } from "../types";

export const NODE_WIDTH = 220;
export const NODE_HEIGHT = 76;

export interface GraphNode {
  key: string;
  needs: string[];
  position?: { x: number; y: number } | null;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  /** How the target waits for the source; drawn as the edge label and colour. */
  when: NodeWhen;
}

/** Left-to-right dagre layout; a node with a saved position keeps it. */
export function layoutPositions(nodes: GraphNode[]): Map<string, { x: number; y: number }> {
  const graph = new dagre.graphlib.Graph();
  graph.setGraph({ rankdir: "LR", nodesep: 40, ranksep: 80 });
  graph.setDefaultEdgeLabel(() => ({}));
  const keys = new Set(nodes.map((n) => n.key));
  for (const n of nodes) graph.setNode(n.key, { width: NODE_WIDTH, height: NODE_HEIGHT });
  for (const n of nodes) for (const dep of n.needs) if (keys.has(dep)) graph.setEdge(dep, n.key);
  dagre.layout(graph);
  return new Map(
    nodes.map((n) => {
      const laid = graph.node(n.key);
      const auto = { x: laid.x - NODE_WIDTH / 2, y: laid.y - NODE_HEIGHT / 2 };
      return [n.key, n.position ?? auto];
    }),
  );
}

/** One edge per `needs` entry, labelled with the target's `when`. */
export function graphEdges(nodes: (GraphNode & { when?: NodeWhen | null })[]): GraphEdge[] {
  const keys = new Set(nodes.map((n) => n.key));
  return nodes.flatMap((n) =>
    n.needs
      .filter((dep) => keys.has(dep))
      .map((dep) => ({ id: `${dep}->${n.key}`, source: dep, target: n.key, when: n.when ?? "success" })),
  );
}
