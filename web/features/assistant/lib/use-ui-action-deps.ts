"use client";

import { useTheme } from "@sld/ui";
import { useRouter } from "next/navigation";
import { useMemo } from "react";
import { highlightTarget } from "./highlight";
import type { UiActionDeps } from "./ui-actions";

/** What the UI actions drive: the Next router, the theme and the page's buttons. */
export function useUiActionDeps(): UiActionDeps {
  const router = useRouter();
  const { theme, setTheme } = useTheme();
  return useMemo(
    () => ({
      push: (href) => router.push(href),
      setTheme: (next) =>
        setTheme(next ?? (theme === "dark" ? "light" : "dark")),
      highlight: highlightTarget,
    }),
    [router, theme, setTheme],
  );
}
