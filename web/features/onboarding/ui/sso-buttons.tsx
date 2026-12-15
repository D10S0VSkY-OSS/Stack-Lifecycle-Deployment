"use client";

import { useQuery } from "@tanstack/react-query";
import { GoogleLogo, MicrosoftLogo } from "@sld/ui/provider-logos";
import { useTranslations } from "@/lib/i18n-client";

type Provider = { name: string; label: string };

const LOGOS: Record<string, typeof GoogleLogo> = { google: GoogleLogo, entra: MicrosoftLogo };

/** One button per provider this install has configured; none configured, nothing shown. */
export function SsoButtons({ returnTo }: { returnTo: string }) {
  const t = useTranslations("auth");
  const { data: providers = [] } = useQuery({
    queryKey: ["auth", "providers"],
    queryFn: async () => (await (await fetch("/api/auth/providers")).json()) as Provider[],
    staleTime: Infinity,
  });
  if (providers.length === 0) return null;
  return (
    <div className="flex flex-col gap-2">
      {providers.map(({ name }) => {
        const Logo = LOGOS[name];
        const href = `/auth/${name}/start?returnTo=${encodeURIComponent(returnTo)}`;
        return (
          <a className="sld-btn sld-btn-outline w-full" href={href} key={name}>
            {Logo ? <Logo size={18} /> : null}
            {t("continueWith", { provider: t(`providers.${name}`) })}
          </a>
        );
      })}
      <p className="my-2 text-center text-xs text-muted-foreground">
        {t("or")}
      </p>
    </div>
  );
}
