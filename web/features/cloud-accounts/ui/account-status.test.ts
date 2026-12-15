import { describe, expect, it } from "vitest";
import { translate, type Values } from "@/lib/i18n";
import { reasonText } from "./account-status";

// Every code the API and the worker can store (account_check.py, checks.py, migration.py).
const CODES = [
  "invalid_credentials",
  "access_denied",
  "expired_credentials",
  "provider_unavailable",
  "provider_not_checkable",
  "undecryptable",
  "check_failed",
  "check_unavailable",
];

describe("check reasons", () => {
  const t = (key: string, values?: Values) => translate(`cloudAccounts.status.${key}`, values);

  it("has words for every code the API sends", () => {
    for (const code of CODES) expect(reasonText(t, code)).not.toContain(code);
  });

  it("reads an unknown code as a generic reason, never as a key path", () => {
    expect(reasonText(t, "brand_new")).toBe(t("reasons.unknown"));
  });
});
