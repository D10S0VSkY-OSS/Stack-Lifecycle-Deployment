"use client";

import { BrandSpinner as UiBrandSpinner } from "@sld/ui/brand";
import { useTranslations } from "@/lib/i18n-client";

type Props = { size?: number; label?: string };

/** The design-system spinner with its screen-reader label in the app's language.
 *  `label=""` still makes it decorative, so it is kept, not replaced. */
export function BrandSpinner({ size, label }: Props) {
  const t = useTranslations("common");
  return <UiBrandSpinner label={label ?? t("loading")} size={size} />;
}
