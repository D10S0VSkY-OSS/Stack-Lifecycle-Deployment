"use client";

import { Button, Textarea } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { VariablesEditorState } from "../lib/use-variables-editor";
import { SchemaForm } from "./schema-form";
import { VariablesFileButton } from "./variables-file-button";

export interface VariablesEditorProps {
  editor: VariablesEditorState;
  json: string;
  onJsonChange: (json: string) => void;
  /** Message of the JSON parse check of the deploy form, already translated. */
  jsonError?: string;
  idPrefix: string;
}

/** Deploy variables as the stack's form, with plain JSON as the escape hatch. */
export function VariablesEditor({ editor, json, onJsonChange, jsonError, idPrefix }: VariablesEditorProps) {
  const t = useTranslations("stackForm.editor");
  const label = t("title");
  const jsonId = `${idPrefix}-variables`;
  const form = editor.jsonMode ? null : editor.form;
  return (
    <section aria-label={label} className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-foreground">{label}</h3>
        <div className="flex flex-wrap items-center justify-end gap-1">
          <VariablesFileButton onLoad={editor.importValues} />
          {editor.form ? (
            <Button onClick={editor.toggleJson} size="sm" type="button" variant="ghost">
              {editor.jsonMode ? t("formMode") : t("jsonMode")}
            </Button>
          ) : null}
        </div>
      </div>
      {form ? (
        <SchemaForm errors={editor.errors} form={form} idPrefix={idPrefix} onChange={editor.set} values={editor.values} />
      ) : (
        <>
          {!editor.form && !editor.loading ? <p className="text-xs text-muted-foreground">{t("noForm")}</p> : null}
          <Textarea
            aria-describedby={jsonError ? `${jsonId}-error` : undefined}
            aria-invalid={Boolean(jsonError)}
            aria-label={label}
            className="min-h-32"
            code
            id={jsonId}
            onChange={(e) => onJsonChange(e.target.value)}
            value={json}
          />
          {jsonError ? (
            <p className="text-xs text-destructive" id={`${jsonId}-error`} role="alert">{jsonError}</p>
          ) : null}
        </>
      )}
    </section>
  );
}
