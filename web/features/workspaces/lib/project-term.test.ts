import { describe, expect, it } from "vitest";
import { translate } from "@/lib/i18n";
import { isLabel, projectTerm, termBody, validTerm } from "./project-term";

const say = (key: string, setting?: Parameters<typeof projectTerm>[0]) =>
  translate(key, projectTerm(setting).values);

const CUENTA = { key: "custom", singular: "cuenta", plural: "cuentas", gender: "f" } as const;
const APP = { key: "application", singular: "", plural: "", gender: "m" } as const;

describe("project term", () => {
  it("says proyecto while nothing is known", () => {
    expect(projectTerm(null)).toMatchObject({
      singular: "proyecto",
      plural: "proyectos",
      gender: "m",
    });
    expect(say("projectTerm.settings.previewNew")).toBe("Nuevo proyecto");
  });

  it("takes a preset's words and gender from the messages, not from the API", () => {
    expect(projectTerm(APP)).toMatchObject({ singular: "aplicación", gender: "f" });
    expect(projectTerm(APP).values).toMatchObject({ Term: "Aplicación", Terms: "Aplicaciones" });
  });

  it("agrees articles and adjectives with the gender", () => {
    expect(say("projectTerm.settings.previewNew", APP)).toBe("Nueva aplicación");
    expect(say("projectTerm.settings.previewAll", APP)).toBe("Todas las aplicaciones");
    expect(say("projectTerm.settings.previewThe", CUENTA)).toBe("Borrar la cuenta «Pagos»");
    expect(say("projectTerm.settings.previewAll", { ...CUENTA, key: "team" })).toBe(
      "Todos los equipos",
    );
    expect(say("onboarding.project.name", CUENTA)).toBe("Nombre de la cuenta");
    expect(say("onboarding.project.name")).toBe("Nombre del proyecto");
  });

  it("agrees list hints and keeps fixed words where the noun is not the term", () => {
    expect(say("admin.pending.squads", CUENTA)).toBe("Cuentas (separadas por comas)");
    expect(say("admin.pending.squads")).toBe("Proyectos (separados por comas)");
    expect(say("admin.integrations.squads", CUENTA)).toBe(
      "Cuentas (separadas por comas, o * para todas)",
    );
    expect(say("projectTerm.pickOrAll")).toBe("— todas, o la de cada proyecto —");
    expect(say("stacks.fieldHelp.squad_access", CUENTA)).toBe("* da acceso a todas las cuentas.");
  });

  it("uses the plural form where a list is meant", () => {
    expect(say("members.table.anyProject", CUENTA)).toBe("todas las cuentas");
    expect(say("deploys.outputs.title", CUENTA)).toBe("Outputs por cuenta y entorno");
  });

  it("validates custom words like the API and sends a preset as its key alone", () => {
    expect(isLabel("línea de negocio")).toBe(true);
    expect(isLabel("dos  espacios") || isLabel("x1") || isLabel("a".repeat(25))).toBe(false);
    expect(termBody({ ...APP })).toEqual({ key: "application" });
    expect(termBody({ ...CUENTA, singular: " cuenta " })).toEqual({ ...CUENTA });
    expect(validTerm({ ...CUENTA, plural: "" })).toBe(false);
  });
});
