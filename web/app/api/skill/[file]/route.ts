import { mcpJson, README_MD, SKILL_MD } from "@/features/admin/lib/skill-bundle";
import { failure, sessionToken } from "@/lib/server/bff";

export const runtime = "nodejs";

const FILES: Record<string, { name: string; type: string; body: () => string }> = {
  skill: { name: "SKILL.md", type: "text/markdown", body: () => SKILL_MD },
  readme: { name: "README.md", type: "text/markdown", body: () => README_MD },
  mcp: {
    name: ".mcp.json",
    type: "application/json",
    body: () => mcpJson(process.env.SLD_MCP_PUBLIC_URL ?? "http://localhost:9009/mcp"),
  },
};

/** Serves one file of the Claude skill bundle to a signed-in user. */
export async function GET(_request: Request, { params }: { params: Promise<{ file: string }> }) {
  if (!(await sessionToken())) return failure(401, "UNAUTHENTICATED");
  const file = FILES[(await params).file];
  if (!file) return failure(404, "NOT_FOUND");
  return new Response(file.body(), {
    headers: {
      "content-type": `${file.type}; charset=utf-8`,
      "content-disposition": `attachment; filename="${file.name}"`,
    },
  });
}
