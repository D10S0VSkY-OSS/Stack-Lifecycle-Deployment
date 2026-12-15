import { DEFAULT_PRESET } from "@sld/ui/theme-presets";
import { cookies, headers } from "next/headers";
import "./globals.css";
import { appearanceInitScript } from "@/features/appearance/lib/init-script";
import { fontVariables } from "./fonts";
import { initialLocale, LOCALE_COOKIE } from "@/lib/locales";
import { Providers } from "./providers";

export const metadata = { title: "Stack Lifecycle Deployment" };

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  // The browser-level language; the signed-in shell then applies mine / the workspace's.
  const locale = initialLocale(
    (await cookies()).get(LOCALE_COOKIE)?.value,
    (await headers()).get("accept-language"),
  );
  return (
    <html
      className={fontVariables}
      data-flavor={DEFAULT_PRESET}
      data-theme="light"
      lang={locale}
      // The init script sets theme, preset and branding before React hydrates.
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: appearanceInitScript() }} />
      </head>
      <body>
        <Providers locale={locale}>
          <div className="flex min-h-screen flex-col">{children}</div>
        </Providers>
      </body>
    </html>
  );
}
