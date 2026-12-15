"use client";

import { Button } from "@sld/ui";
import { Upload } from "lucide-react";
import { useRef, useState, type ChangeEvent } from "react";
import { useTranslations } from "@/lib/i18n-client";
import { parseVariablesFile, VARIABLES_FILE_TYPES } from "../lib/variables-file";
import type { FormValues } from "../types";

/** Loads variables from a tfvars, JSON or YAML file into the editor. */
export function VariablesFileButton({ onLoad }: { onLoad: (values: FormValues) => void }) {
  const t = useTranslations("stackForm.editor");
  const input = useRef<HTMLInputElement>(null);
  const [error, setError] = useState("");
  const read = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    try {
      onLoad(parseVariablesFile(file.name, await file.text()));
      setError("");
    } catch {
      setError(t("fileError", { name: file.name }));
    }
  };
  return (
    <>
      <input accept={VARIABLES_FILE_TYPES} className="sr-only" onChange={read} ref={input} tabIndex={-1} type="file" aria-hidden />
      <Button onClick={() => input.current?.click()} size="sm" type="button" variant="ghost">
        <Upload aria-hidden size={14} />
        {t("loadFile")}
      </Button>
      {error ? <p className="w-full text-xs text-destructive" role="alert">{error}</p> : null}
    </>
  );
}
