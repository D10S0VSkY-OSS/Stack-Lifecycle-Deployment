import { describe, expect, it } from "vitest";
import { iconOf, inferredIcon, isStackIcon, searchIcons } from "./icons";

describe("stack icons", () => {
  it("infers the cloud from the name prefix, with - or _", () => {
    expect(inferredIcon("aws-vpc-poc")).toBe("aws");
    expect(inferredIcon("gcp_bucket")).toBe("gcp");
    expect(inferredIcon("custom_x")).toBeNull();
  });

  it("prefers a stored allowlisted icon and ignores anything else", () => {
    expect(iconOf({ icon: "database", stack_name: "aws-db" })).toBe("database");
    expect(iconOf({ icon: "../evil", stack_name: "azure-net" })).toBe("azure");
    expect(iconOf({ icon: null, stack_name: "pulumi-sqs" })).toBeNull();
    expect(isStackIcon("")).toBe(false);
  });

  it("searches by key or by label", () => {
    const label = (key: string) => (key === "storage" ? "Almacenamiento" : key);
    expect(searchIcons("almac", label)).toEqual(["storage"]);
    expect(searchIcons("", label).length).toBe(21);
  });
});
