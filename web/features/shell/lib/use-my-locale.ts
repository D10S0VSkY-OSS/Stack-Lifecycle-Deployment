"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { WORKSPACES_KEY } from "@/features/workspaces/lib/use-workspaces";
import { useLocaleControl } from "@/lib/i18n-client";
import type { Locale } from "@/lib/locales";

async function saveMyLocale(locale: Locale): Promise<void> {
  const response = await fetch("/api/api/v2/me/preferences", {
    method: "PUT",
    credentials: "include",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ locale }),
  });
  if (!response.ok) throw new Error(`HTTP_${response.status}`);
}

/** My own language, saved on my account (every workspace) and kept by this browser too, so
 * the next page is rendered in it from the start. */
export function useMyLocale() {
  const control = useLocaleControl();
  const queryClient = useQueryClient();
  const save = useMutation({
    mutationFn: saveMyLocale,
    onSuccess: (_, locale) => {
      control.choose(locale);
      control.resolve(locale);
      void queryClient.invalidateQueries({ queryKey: ["me"] });
      void queryClient.invalidateQueries({ queryKey: WORKSPACES_KEY });
    },
  });
  return { locale: control.locale, save };
}
