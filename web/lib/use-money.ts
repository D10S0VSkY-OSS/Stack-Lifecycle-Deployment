"use client";

import { useIntlTag } from "./i18n-client";

/** Whole amounts in a currency, written the UI language's way ("1.234 US$", "US$1,234"). */
export function useMoney() {
  const tag = useIntlTag();
  return (amount: number, currency: string) =>
    new Intl.NumberFormat(tag, { style: "currency", currency, maximumFractionDigits: 0 }).format(amount);
}
