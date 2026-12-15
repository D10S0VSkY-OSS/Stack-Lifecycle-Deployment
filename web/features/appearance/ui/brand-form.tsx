"use client";

import { Button } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { useBrandingDraft } from "../lib/use-branding-draft";
import styles from "./appearance.module.css";
import { ColourPair, FontField, NameField } from "./brand-fields";
import { GradientField } from "./gradient-field";
import { LogoField } from "./logo-field";

type Draft = ReturnType<typeof useBrandingDraft>;

/** Logo, name, colours, typography and sidebar gradient: painted at once, saved by the drawer. */
export function BrandForm({ draft }: { draft: Draft }) {
  const t = useTranslations("appearance.brand");
  const field = { draft: draft.branding, set: draft.set };
  return (
    <section aria-labelledby="appearance-brand" className={styles.section}>
      <h3 className={styles.sectionTitle} id="appearance-brand">
        {t("title")}
      </h3>
      <LogoField
        onPick={async (file) => (draft.pickLogo(file), null)}
        onRemove={async () => (draft.removeLogo(), null)}
        src={draft.logoSrc}
      />
      <NameField {...field} />
      <ColourPair {...field} legend={t("colours")} names={["primary", "accent"]} />
      <ColourPair
        {...field}
        help={t("surfacesHelp")}
        legend={t("surfaces")}
        names={["background", "text"]}
      />
      <FontField {...field} />
      <GradientField
        onChange={({ top, bottom }) => draft.set({ sidebarTop: top, sidebarBottom: bottom })}
        value={{ top: draft.branding.sidebarTop, bottom: draft.branding.sidebarBottom }}
      />
      {draft.issues.map((issue) => (
        <p className={styles.error} key={issue} role="alert">
          {t(`errors.${issue}`)}
        </p>
      ))}
      <Button className={styles.resetButton} onClick={draft.reset} type="button" variant="outline">
        {t("reset")}
      </Button>
    </section>
  );
}
