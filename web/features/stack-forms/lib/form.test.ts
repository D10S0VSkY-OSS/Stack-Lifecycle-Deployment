import { describe, expect, it } from "vitest";
import type { FormField, StackFormSchema } from "../types";
import { initialValues, SECRET_PLACEHOLDER, toVariables, withEnvironment } from "./values";
import { formErrors } from "./zod-schema";

const field = (over: Partial<FormField>): FormField => ({
  kind: "string", widget: "text", label: "", help: "", options: [], default: null,
  required: false, pattern: null, visible_when: null, env_defaults: {}, sensitive: false,
  subfields: [], status: "ok", ...over,
});

const FORM: StackFormSchema = {
  version: 1,
  customized: true,
  sections: [{ id: "s", title: "S", fields: ["region", "azs", "nat", "nat_ip", "pass", "gone"] }],
  fields: {
    region: field({ widget: "select", options: ["eu-west-1", "us-east-1"], default: "eu-west-1",
      env_defaults: { prod: "us-east-1" } }),
    azs: field({ kind: "list", widget: "multiselect", options: ["a", "b"], default: ["a"] }),
    nat: field({ kind: "bool", widget: "toggle", default: false }),
    nat_ip: field({ required: true, pattern: "[0-9.]+", visible_when: { field: "nat", equals: true } }),
    pass: field({ sensitive: true, widget: "password" }),
    gone: field({ status: "removed" }),
  },
};

describe("stack form values", () => {
  it("starts from env defaults and keeps a clone's values", () => {
    expect(initialValues(FORM, "prod").region).toBe("us-east-1");
    expect(initialValues(FORM, "dev", { region: "eu-west-1", other: 1 })).toMatchObject({ other: 1 });
    expect(initialValues(FORM, "dev")).not.toHaveProperty("gone");
  });

  it("re-applies env defaults only to untouched fields", () => {
    const values = initialValues(FORM, "dev");
    expect(withEnvironment(FORM, values, "prod", new Set()).region).toBe("us-east-1");
    expect(withEnvironment(FORM, values, "prod", new Set(["region"])).region).toBe("eu-west-1");
  });

  it("drops hidden fields and blank secrets from the payload", () => {
    const sent = toVariables(FORM, { region: "eu-west-1", nat: false, nat_ip: "1.1.1.1", pass: "" });
    expect(sent).toEqual({ region: "eu-west-1", nat: false });
  });
});

describe("formErrors", () => {
  it("checks options, types, patterns and conditional required", () => {
    expect(formErrors(FORM, { region: "mars", azs: ["a"], nat: false })).toEqual({ region: "options" });
    expect(formErrors(FORM, { azs: ["c"], nat: "yes" })).toEqual({ azs: "options", nat: "type" });
    expect(formErrors(FORM, { nat: true })).toEqual({ nat_ip: "required" });
    expect(formErrors(FORM, { nat: true, nat_ip: "abc" })).toEqual({ nat_ip: "pattern" });
    expect(formErrors(FORM, { nat: true, nat_ip: "10.0.0.1" })).toEqual({});
  });
});

describe("masked secrets", () => {
  it("send the placeholder back untouched so the API keeps the stored value", () => {
    const form = { ...FORM, fields: { ...FORM.fields, pass: field({ sensitive: true, required: true, pattern: "x+" }) } };
    const values = { nat: false, pass: SECRET_PLACEHOLDER };
    expect(formErrors(form, values)).toEqual({});
    expect(toVariables(form, values).pass).toBe(SECRET_PLACEHOLDER);
  });
});
