import type { ReactNode } from "react";
import { AmbientBackground } from "@sld/ui";
import { BrandMark } from "@sld/ui/brand";
import { useTranslations } from "@/lib/i18n-client";

export const STEP_COUNT = 3;

/** The centred page every onboarding step shares: step, title, intro, content. */
export function OnboardingFrame(props: {
  step: number;
  title: string;
  intro: string;
  wide?: boolean;
  children: ReactNode;
}) {
  const t = useTranslations("onboarding");
  const width = props.wide ? "max-w-4xl" : "max-w-md";
  return (
    <AmbientBackground className="flex min-h-svh items-center justify-center bg-background p-6">
      <main className={`mx-auto flex w-full ${width} flex-col gap-6`}>
        <header className="sld-mark-ink flex flex-col items-center gap-3 text-center">
          <BrandMark size={36} />
          <p className="text-xs font-semibold text-muted-foreground">
            {t("steps", { current: props.step, total: STEP_COUNT })}
          </p>
          <h1 className="text-2xl font-bold text-foreground">{props.title}</h1>
          <p className="max-w-xl text-sm text-muted-foreground">{props.intro}</p>
        </header>
        {props.children}
      </main>
    </AmbientBackground>
  );
}
