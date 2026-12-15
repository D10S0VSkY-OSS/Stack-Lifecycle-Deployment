"use client";

import { Plus, X } from "lucide-react";
import type { ReactNode } from "react";
import { Button, Input, Label, Switch, Textarea } from "@sld/ui";
import { IconButton } from "@sld/ui/icon-button";
import { useTranslations } from "@/lib/i18n-client";
import type { FormField, Kind } from "../types";

type Obj = Record<string, unknown>;
type Props = { id: string; field: FormField; value: unknown; onChange: (v: unknown) => void };
type CellProps = { id: string; value: unknown; onChange: (v: unknown) => void };

const asObject = (v: unknown): Obj => (v && typeof v === "object" && !Array.isArray(v) ? (v as Obj) : {});
const asRows = (v: unknown): Obj[] => (Array.isArray(v) ? v.map(asObject) : []);
const text = (v: unknown) => (v === undefined || v === null ? "" : String(v));

/** One primitive attribute of an object type. */
const CELLS: Partial<Record<Kind, (p: CellProps) => ReactNode>> = {
  number: (p) => (
    <Input
      id={p.id}
      onChange={(e) => p.onChange(e.target.value === "" ? "" : Number(e.target.value))}
      type="number"
      value={text(p.value)}
    />
  ),
  bool: (p) => <Switch checked={p.value === true} id={p.id} onCheckedChange={p.onChange} />,
};
const StringCell = (p: CellProps) => <Input id={p.id} onChange={(e) => p.onChange(e.target.value)} value={text(p.value)} />;

function ObjectFields({ id, field, value, onChange }: { id: string; field: FormField; value: Obj; onChange: (v: Obj) => void }) {
  return (
    <div className="grid gap-2 sm:grid-cols-2">
      {field.subfields.map((sub) => {
        const Cell = CELLS[sub.kind] ?? StringCell;
        const cellId = `${id}-${sub.name}`;
        return (
          <div className="flex flex-col gap-1" key={sub.name}>
            <Label htmlFor={cellId}>{sub.name}</Label>
            <Cell id={cellId} onChange={(v) => onChange({ ...value, [sub.name]: v })} value={value[sub.name]} />
          </div>
        );
      })}
    </div>
  );
}

/** Raw JSON when the attributes of the type could not be read. */
function RawJson({ id, value, onChange }: Omit<Props, "field">) {
  return (
    <Textarea
      code
      id={id}
      onChange={(e) => {
        try {
          onChange(JSON.parse(e.target.value));
        } catch {
          onChange(e.target.value);
        }
      }}
      defaultValue={JSON.stringify(value ?? null, null, 2)}
    />
  );
}

export function GroupWidget({ id, field, value, onChange }: Props) {
  if (!field.subfields.length) return <RawJson id={id} onChange={onChange} value={value} />;
  return (
    <div className="rounded-lg border border-border p-3">
      <ObjectFields field={field} id={id} onChange={onChange} value={asObject(value)} />
    </div>
  );
}

export function RowsWidget({ id, field, value, onChange }: Props) {
  const t = useTranslations("stackForm.input");
  if (!field.subfields.length) return <RawJson id={id} onChange={onChange} value={value} />;
  const rows = asRows(value);
  const write = (next: Obj[]) => onChange(next);
  return (
    <div className="flex flex-col gap-2" id={id}>
      {rows.map((row, index) => (
        <div className="flex items-start gap-2 rounded-lg border border-border p-3" key={index}>
          <div className="flex-1">
            <ObjectFields
              field={field}
              id={`${id}-${index}`}
              onChange={(next) => write(rows.map((r, i) => (i === index ? next : r)))}
              value={row}
            />
          </div>
          <IconButton
            icon={<X aria-hidden size={14} />}
            label={t("removeRow", { n: index + 1 })}
            onClick={() => write(rows.filter((_, i) => i !== index))}
          />
        </div>
      ))}
      <div>
        <Button onClick={() => write([...rows, {}])} size="sm" type="button" variant="outline">
          <Plus aria-hidden size={14} />
          {t("addRow")}
        </Button>
      </div>
    </div>
  );
}
