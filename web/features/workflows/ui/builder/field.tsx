"use client";

import type { ReactNode } from "react";
import { Input, Label, Select } from "@sld/ui";

export function Field({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children}
    </div>
  );
}

type TextProps = {
  id: string;
  label: string;
  value: string | number | undefined;
  onChange: (value: string) => void;
  type?: string;
};

export function TextField({ id, label, value, onChange, type = "text" }: TextProps) {
  return (
    <Field id={id} label={label}>
      <Input id={id} onChange={(e) => onChange(e.target.value)} type={type} value={value ?? ""} />
    </Field>
  );
}

type SelectProps = {
  id: string;
  label: string;
  value: string | undefined;
  options: { value: string; label: string }[];
  onChange: (value: string) => void;
  placeholder?: string;
};

export function SelectField({ id, label, value, options, onChange, placeholder }: SelectProps) {
  return (
    <Field id={id} label={label}>
      <Select id={id} onChange={(e) => onChange(e.target.value)} value={value ?? ""}>
        {placeholder !== undefined ? <option value="">{placeholder}</option> : null}
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </Select>
    </Field>
  );
}
