"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Card, Input, Label, Select } from "@sld/ui";
import { useProjects } from "@/features/onboarding/lib/api";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import type { Budget } from "@/lib/sld";
import { useTranslations } from "@/lib/i18n-client";
import { budgetsApi } from "../lib/budgets-v2";
import { DeleteAction } from "./delete-action";

export function money(n: number, currency: string): string {
  return `${n.toFixed(2)} ${currency}`;
}

export function CreateBudgetCard() {
  const tp = useTranslations("projectTerm");
  const col = useTranslations("columns");
  const f = useTranslations("screens.forms");
  const qc = useQueryClient();
  const ws = useWorkspaces().current?.slug ?? "";
  const projects = useProjects(ws).data ?? [];
  const [squad, setSquad] = useState("");
  const [amount, setAmount] = useState("100");
  const [currency, setCurrency] = useState("USD");
  const [notes, setNotes] = useState("");
  const create = useMutation({
    mutationFn: () =>
      budgetsApi(ws).create({ project: squad, amount: Number(amount), currency, notes: notes || null }),
    onSuccess: () => {
      setSquad("");
      setNotes("");
      void qc.invalidateQueries({ queryKey: ["budgets"] });
      void qc.invalidateQueries({ queryKey: ["finops"] });
    },
  });
  return (
    <Card className="flex flex-col gap-3 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">
        {tp("newBudget")}
      </h2>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="b-squad">{tp("label")}</Label>
          <Select id="b-squad" onChange={(e) => setSquad(e.target.value)} value={squad}>
            <option value="">{f("pick")}</option>
            {projects.map((p) => (
              <option key={p.id} value={p.slug}>{p.name}</option>
            ))}
          </Select>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="b-amount">{col("amount")}</Label>
          <Input id="b-amount" onChange={(e) => setAmount(e.target.value)} type="number" value={amount} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="b-cur">{f("currency")}</Label>
          <Input id="b-cur" onChange={(e) => setCurrency(e.target.value)} value={currency} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="b-notes">{col("notes")}</Label>
          <Input id="b-notes" onChange={(e) => setNotes(e.target.value)} value={notes} />
        </div>
      </div>
      <div>
        <Button
          disabled={!squad || !amount || create.isPending}
          onClick={() => create.mutate()}
        >
          {f("createBudget")}
        </Button>
      </div>
      {create.isError ? (
        <p className="text-sm text-destructive">{String(create.error)}</p>
      ) : null}
    </Card>
  );
}

export function BudgetRowActions({ budget }: { budget: Budget }) {
  const t = useTranslations("ops.finops");
  const common = useTranslations("common");
  const qc = useQueryClient();
  const api = budgetsApi(useWorkspaces().current?.slug ?? "");
  const [editing, setEditing] = useState(false);
  const [amount, setAmount] = useState(String(budget.amount));
  const invalidate = () => {
    void qc.invalidateQueries({ queryKey: ["budgets"] });
    void qc.invalidateQueries({ queryKey: ["finops"] });
  };
  const patch = useMutation({
    mutationFn: () => api.change(budget.id, Number(amount)),
    onSuccess: () => {
      setEditing(false);
      invalidate();
    },
  });
  if (editing) {
    return (
      <span className="flex items-center justify-end gap-2">
        <Input
          className="h-8 w-24"
          onChange={(e) => setAmount(e.target.value)}
          type="number"
          value={amount}
        />
        <Button disabled={patch.isPending} onClick={() => patch.mutate()} size="sm">
          {common("save")}
        </Button>
        <Button onClick={() => setEditing(false)} size="sm" variant="ghost">
          {common("cancel")}
        </Button>
      </span>
    );
  }
  return (
    <span className="flex items-center justify-end gap-2">
      <Button onClick={() => setEditing(true)} size="sm" variant="outline">
        {common("edit")}
      </Button>
      <DeleteAction
        body={t("deleteBody")}
        invalidate={[["budgets"], ["finops"]]}
        path={api.path(budget.id)}
        title={t("deleteTitle", { squad: budget.squad })}
      />
    </span>
  );
}
