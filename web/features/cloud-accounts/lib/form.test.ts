import { describe, expect, it } from "vitest";
import type { Account, ProviderCard } from "./api";
import { parseVariables, toCreate, toEditValues, toUpdate } from "./form";

describe("connect form", () => {
  it("reads KEY=value lines, keeping '=' inside values", () => {
    expect(parseVariables("A=1\n\n B=x=y \n=nope")).toEqual({ A: "1", B: "x=y" });
  });

  it("sends only filled fields, all-projects as an opt-in, no keys when keyless", () => {
    const card: ProviderCard = {
      key: "aws",
      modes: ["credentials"],
      settings: [],
      credentials: [],
      keyless: null,
      external_id: null,
    };
    const body = toCreate(
      card,
      {
        name: " prod ",
        mode: "keyless",
        region: "eu-west-1",
        settings: { role_arn: "arn:r", use_irsa: false },
        credentials: { access_key_id: "AK" },
        variables: "",
        rows: [{ project: "*all", environment: "e1" }, { project: "", environment: "" }],
      },
    );
    expect(body).toEqual({
      provider: "aws",
      name: "prod",
      mode: "keyless",
      region: "eu-west-1",
      settings: { role_arn: "arn:r" },
      credentials: {},
      variables: {},
      bindings: [{ all_projects: true, environment: "e1" }],
    });
  });
});

describe("edit form", () => {
  const account: Account = {
    id: "a1",
    provider: "aws",
    name: "prod",
    mode: "credentials",
    region: "eu-west-1",
    settings: { role_arn: "arn:old" },
    credential_hints: { access_key_id: "••••ABCD" },
    variable_names: ["TF_VAR_x"],
    has_secret: true,
    status: "ready",
    reason: null,
    checked_at: null,
    bindings: [],
  };

  it("starts from public values with every secret blank", () => {
    expect(toEditValues(account)).toEqual({
      name: "prod",
      region: "eu-west-1",
      settings: { role_arn: "arn:old" },
      credentials: {},
      variables: "",
    });
  });

  it("sends settings whole, only typed credentials, and keeps variables when blank", () => {
    const untouched = toUpdate(account, toEditValues(account));
    expect(untouched).toEqual({ settings: { role_arn: "arn:old" } });
    const edited = toUpdate(account, {
      ...toEditValues(account),
      name: " prod-eu ",
      settings: { role_arn: "" },
      credentials: { access_key_id: "", secret_access_key: "NEW" },
      variables: "TF_VAR_y=1",
    });
    expect(edited).toEqual({
      name: "prod-eu",
      settings: {},
      credentials: { secret_access_key: "NEW" },
      variables: { TF_VAR_y: "1" },
    });
  });

  it("never sends credentials for a keyless account", () => {
    const keyless = { ...account, mode: "keyless" as const };
    const body = toUpdate(keyless, { ...toEditValues(keyless), credentials: { secret_access_key: "x" } });
    expect(body.credentials).toBeUndefined();
  });
});
