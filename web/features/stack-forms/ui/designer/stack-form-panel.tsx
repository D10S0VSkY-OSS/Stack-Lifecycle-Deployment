"use client";

import { useState } from "react";
import { Button, Card } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { useStackForm } from "../../lib/queries";
import { FormDesigner } from "./form-designer";

/** Stack detail block: opens the designer of the stack's deploy form. */
export function StackFormPanel({ stackId }: { stackId: number }) {
  const t = useTranslations("stackForm.designer");
  const { data: form } = useStackForm(stackId);
  const [designing, setDesigning] = useState(false);
  if (!form || !Object.keys(form.fields).length) return null;
  return (
    <section className="flex flex-col gap-2">
      <h2 className="text-sm font-semibold text-muted-foreground">{t("title")}</h2>
      {designing ? (
        <FormDesigner initial={form} onClose={() => setDesigning(false)} stackId={stackId} />
      ) : (
        <Card className="flex flex-wrap items-center justify-between gap-3 p-5">
          <p className="text-sm text-muted-foreground">{form.customized ? t("intro") : t("auto")}</p>
          <Button onClick={() => setDesigning(true)} variant="outline">{t("open")}</Button>
        </Card>
      )}
    </section>
  );
}
