"use client";

import { SegmentedControl } from "@sld/ui/segmented";
import { usePathname, useRouter } from "next/navigation";
import { useTranslations } from "@/lib/i18n-client";
import type { Dashboard } from "../contracts";

/** The visible name: the seeded insights board reads as the main one. */
export function useBoardName() {
  const t = useTranslations("analytics.boards");
  return (board: Dashboard) => (board.kind === "insight" ? t("main") : board.name);
}

type Props = { boards: Dashboard[]; current: string };

/** One tab per dashboard; the chosen one lives in the URL (`?board=`). */
export function DashboardTabs({ boards, current }: Props) {
  const t = useTranslations("analytics.boards");
  const router = useRouter();
  const pathname = usePathname();
  const nameOf = useBoardName();
  return (
    <SegmentedControl
      label={t("tabs")}
      options={boards.map((board) => ({ id: board.id, label: nameOf(board) }))}
      value={current}
      onChange={(id) =>
        router.replace(`${pathname}?board=${encodeURIComponent(id)}`, { scroll: false })
      }
    />
  );
}
