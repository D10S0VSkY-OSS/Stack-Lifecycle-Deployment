// @vitest-environment jsdom
import { renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { projectTerm } from "@/features/workspaces/lib/project-term";
import { MessageValuesProvider, useTranslations } from "./i18n-client";

describe("useTranslations under a workspace", () => {
  it("fills the workspace's term into every message", () => {
    const values = projectTerm({ key: "account", singular: "", plural: "", gender: "m" }).values;
    const wrapper = ({ children }: { children: React.ReactNode }) => (
      <MessageValuesProvider values={values}>{children}</MessageValuesProvider>
    );
    const t = renderHook(() => useTranslations("deployments"), { wrapper }).result.current;
    expect(t("allSquads")).toBe("Todas las cuentas");
    expect(t("squadFilter")).toBe("Cuenta");
  });

  it("says proyecto without a provider", () => {
    const t = renderHook(() => useTranslations("deployments")).result.current;
    expect(t("allSquads")).toBe("Todos los proyectos");
  });
});
