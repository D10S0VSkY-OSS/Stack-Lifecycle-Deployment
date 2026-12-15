"use client";

import type { ComponentProps } from "react";
import { Card } from "@sld/ui";
import { Markdown } from "@sld/ui/markdown";
import { useTranslations } from "@/lib/i18n-client";
import { mermaidSource } from "../lib/mermaid-source";
import { useStackReadme } from "../lib/queries";
import { MermaidDiagram } from "./mermaid-diagram";

/** README.md of the stack's folder at its branch, read by the API from its git repo. */
export function StackReadme({ stackId }: { stackId: number }) {
  const t = useTranslations("stacks.readme");
  const { data, isPending, isError } = useStackReadme(stackId);
  const components = {
    pre: ({ node, children }: ComponentProps<"pre"> & { node?: Parameters<typeof mermaidSource>[0] }) => {
      const source = mermaidSource(node);
      return source ? <MermaidDiagram label={t("diagram")} source={source} /> : <pre>{children}</pre>;
    },
  };
  return (
    <section aria-busy={isPending}>
      <h2 className="mb-2 text-sm font-semibold text-muted-foreground">{t("title")}</h2>
      <Card className="p-5 text-sm">
        {data ? <Markdown components={components}>{data.markdown}</Markdown> : null}
        {isPending ? <p className="text-muted-foreground">{t("loading")}</p> : null}
        {isError ? <p className="text-muted-foreground">{t("missing")}</p> : null}
      </Card>
    </section>
  );
}
