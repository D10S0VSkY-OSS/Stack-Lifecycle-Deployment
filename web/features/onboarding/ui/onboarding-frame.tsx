import type { ReactNode } from "react";
import { AmbientBackground } from "@sld/ui";
import { BrandMark } from "@sld/ui/brand";

/** The centred page that creates a workspace. */
export function OnboardingFrame(props: {
  title: string;
  intro: string;
  children: ReactNode;
}) {
  return (
    <AmbientBackground className="flex min-h-svh items-center justify-center bg-background p-6">
      <main className="mx-auto flex w-full max-w-md flex-col gap-6">
        <header className="sld-mark-ink flex flex-col items-center gap-3 text-center">
          <BrandMark size={36} />
          <h1 className="text-2xl font-bold text-foreground">{props.title}</h1>
          <p className="max-w-xl text-sm text-muted-foreground">{props.intro}</p>
        </header>
        {props.children}
      </main>
    </AmbientBackground>
  );
}
