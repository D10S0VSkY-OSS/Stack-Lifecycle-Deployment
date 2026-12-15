"use client";
import { useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ThemeProvider } from "@sld/ui";
import { AppearanceProvider } from "@/features/appearance/ui/appearance-provider";
import { LocaleProvider } from "@/lib/i18n-client";
import type { Locale } from "@/lib/locales";

export function Providers({ children, locale }: { children: React.ReactNode; locale: Locale }) {
  const [queryClient] = useState(() => new QueryClient());
  return (
    <LocaleProvider initial={locale}>
      <ThemeProvider defaultTheme="light">
        <AppearanceProvider>
          <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
        </AppearanceProvider>
      </ThemeProvider>
    </LocaleProvider>
  );
}
