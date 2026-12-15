import { expect, it, vi } from "vitest";
import { es } from "@/messages/es";
import { KINDS } from "./cloud-cards";

vi.mock("@/features/cloud-accounts/ui/connect-form", () => ({ ConnectForm: () => null }));

it("has a name and subtitle for every cloud card", () => {
  const cards = es.onboarding.cloud.cards as Record<string, { name?: string; subtitle?: string }>;
  for (const kind of KINDS) {
    expect(cards[kind]?.name, kind).toBeTruthy();
    expect(cards[kind]?.subtitle, kind).toBeTruthy();
  }
});
