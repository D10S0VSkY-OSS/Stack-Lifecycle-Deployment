import { existsSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { isGalleryPath } from "@/features/stacks/lib/gallery";
import { isStackIcon } from "@/features/stacks/lib/icons";
import { APP_NAME, isApp } from "./apps";
import { countFilters, facetValues, NO_FILTERS, providerName, search, type Blueprint } from "./catalogue";
import { isStarter, STARTER_IDS, STARTERS, starterStack } from "./starters";

const item = (name: string, over: Partial<Blueprint> = {}): Blueprint => ({
  source: "team",
  name,
  title: name,
  description: "",
  href: "/",
  iac_type: "terraform",
  ...over,
});
const names = (items: Blueprint[]) => items.map((i) => i.name);

describe("blueprint catalogue", () => {
  const all = [
    item("aws_vpc", { description: "A private network", tags: ["core"] }),
    item("AWS-queue", { iac_type: "pulumi" }),
    item("gcp_bucket", { iac_type: null, source: "starter" }),
    item("custom_thing"),
    item("promote", { source: "workflow", iac_type: undefined }),
  ];

  it("offers the values present, and none that does not apply", () => {
    expect(facetValues(all, "provider")).toEqual(["AWS", "Google Cloud"]);
    expect(facetValues(all, "engine")).toEqual(["Pulumi", "Terraform"]);
    expect(facetValues(all, "source")).toEqual(["starter", "team", "workflow"]);
  });

  it("finds every word of the query, in any field and case", () => {
    expect(search(all, "", NO_FILTERS)).toHaveLength(5);
    expect(names(search(all, " CORE  network ", NO_FILTERS))).toEqual(["aws_vpc"]);
    expect(names(search(all, "google", NO_FILTERS))).toEqual(["gcp_bucket"]);
  });

  it("joins the values of a filter with or, and the filters with and", () => {
    const filters = { ...NO_FILTERS, provider: ["AWS", "Google Cloud"] };
    expect(names(search(all, "", filters))).toEqual(["aws_vpc", "AWS-queue", "gcp_bucket"]);
    expect(names(search(all, "", { ...filters, engine: ["Pulumi"] }))).toEqual(["AWS-queue"]);
    expect(countFilters({ ...filters, engine: ["Pulumi"] })).toBe(3);
  });
});

describe("applications", () => {
  it("accepts the names that the API accepts", () => {
    const valid = (name: string) => new RegExp(`^(?:${APP_NAME})$`, "v").test(name);
    expect(["a", "shop", "my-shop-2", "a".repeat(49)].every(valid)).toBe(true);
    expect(["", "Shop", "-shop", "shop-", "2shop", "a/b", "a".repeat(50)].some(valid)).toBe(false);
  });

  it("run on Google Cloud, whatever their name", () => {
    const app = item("nextjs", { source: "app", mark: "nextjs" });
    expect(isApp("nextjs") && facetValues([app], "provider")).toEqual(["Google Cloud"]);
  });
});

describe("starters", () => {
  it.each(STARTER_IDS)("%s has its folder, its icon and its cover", (id) => {
    const stack = starterStack(id, "x");
    const folder = join(process.cwd(), "..", stack.project_path);
    const { service } = STARTERS[id];
    expect(existsSync(join(folder, STARTERS[id].iac_type === "helm" ? "values.yaml" : "variables.tf"))).toBe(true);
    expect(isStackIcon(stack.icon)).toBe(true);
    expect(providerName(id)).toBeDefined();
    if (service) {
      expect(isGalleryPath(service)).toBe(true);
      expect(existsSync(join(process.cwd(), "public", service))).toBe(true);
    }
  });

  it("does not take an object's own keys for a starter", () => {
    expect(isStarter("aws_static_site")).toBe(true);
    expect(isStarter("constructor")).toBe(false);
  });
});
