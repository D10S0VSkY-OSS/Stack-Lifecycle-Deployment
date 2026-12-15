import { Card } from "@sld/ui";
import { Markdown } from "@sld/ui/markdown";
import { DOCS_MARKDOWN } from "@/features/records/lib/docs-content";

export default function DocsPage() {
  return (
    <Card className="max-w-4xl p-6">
      <Markdown>{DOCS_MARKDOWN}</Markdown>
    </Card>
  );
}
