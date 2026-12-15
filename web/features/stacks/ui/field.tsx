"use client";

import type { ReactNode } from "react";
import { Label } from "@sld/ui";

/** A labelled control with its help line (`${id}-help`) and inline error. */
export function Field({ id, label, help, error, children, wide }: {
  id: string;
  label: string;
  help?: string;
  error?: string;
  children: ReactNode;
  wide?: boolean;
}) {
  return (
    <div className={`flex flex-col gap-1.5 ${wide ? "sm:col-span-2" : ""}`}>
      <Label htmlFor={id}>{label}</Label>
      {children}
      {help ? <p className="text-xs text-muted-foreground" id={`${id}-help`}>{help}</p> : null}
      {error ? <p className="text-xs text-destructive" id={`${id}-error`} role="alert">{error}</p> : null}
    </div>
  );
}
