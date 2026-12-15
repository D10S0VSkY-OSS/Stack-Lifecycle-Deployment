"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import type { BoardFilters } from "../lib/filters";

export type BoardView = "board" | "list";

/** View and filters live in the URL, so a filtered board can be shared or reloaded. */
export function useBoardFilters() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const filters: BoardFilters = {
    q: params.get("q") ?? "",
    env: params.get("env") ?? "",
    squad: params.get("squad") ?? "",
    status: params.get("status") ?? "",
    drift: params.get("drift") === "1",
    approval: params.get("approval") === "1",
    cloud: params.get("cloud") ?? "",
    engine: params.get("engine") ?? "",
  };
  const view: BoardView = params.get("view") === "list" ? "list" : "board";
  const set = (key: string, value: string | boolean) => {
    const next = new URLSearchParams(params);
    const text = typeof value === "boolean" ? (value ? "1" : "") : value;
    if (text) next.set(key, text);
    else next.delete(key);
    router.replace(`${pathname}?${next}`, { scroll: false });
  };
  return { filters, view, set };
}
