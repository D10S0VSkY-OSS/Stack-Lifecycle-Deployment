import { describe, expect, it } from "vitest";
import type { Deployment } from "@/lib/sld";
import { distinct, matches, type BoardFilters } from "./filters";

const deploy = (over: Partial<Deployment>) =>
  ({
    name: "vpc-core",
    stack_name: "aws_vpc",
    squad: "platform",
    environment: "prod",
    username: "ana",
    ...over,
  }) as Deployment;
const NONE: BoardFilters = {
  q: "",
  env: "",
  squad: "",
  status: "",
  drift: false,
  approval: false,
  cloud: "",
  engine: "",
};

describe("board filters", () => {
  it("narrows by provider tab and by engine", () => {
    const gcpPulumi = deploy({ cloud: "gcp", engine: "pulumi" });
    expect(matches(gcpPulumi, { ...NONE, cloud: "gcp", engine: "pulumi" })).toBe(true);
    expect(matches(gcpPulumi, { ...NONE, cloud: "aws" })).toBe(false);
    expect(matches(gcpPulumi, { ...NONE, engine: "terraform" })).toBe(false);
  });

  it("matches every search word against several fields", () => {
    expect(matches(deploy({}), { ...NONE, q: "aws PROD" })).toBe(true);
    expect(matches(deploy({}), { ...NONE, q: "aws staging" })).toBe(false);
  });
  it("applies environment, drift and approval filters", () => {
    expect(matches(deploy({}), { ...NONE, env: "dev" })).toBe(false);
    expect(matches(deploy({ drift: true }), { ...NONE, drift: true })).toBe(true);
    expect(
      matches(deploy({ requires_approval: true, approved: true }), { ...NONE, approval: true }),
    ).toBe(false);
  });
  it("keeps only the asked board column", () => {
    expect(matches(deploy({}), { ...NONE, status: "failed" }, "failed")).toBe(true);
    expect(matches(deploy({}), { ...NONE, status: "failed" }, "deployed")).toBe(false);
  });
  it("lists distinct sorted values without blanks", () => {
    expect(
      distinct(
        [
          deploy({ squad: "b" }),
          deploy({ squad: "a" }),
          deploy({ squad: "b" }),
          deploy({ squad: "" }),
        ],
        (d) => d.squad,
      ),
    ).toEqual(["a", "b"]);
  });
});
