import { describe, expect, it } from "vitest";
import type { Deployment } from "@/lib/sld";
import { CLOUDS, cloudCounts, cloudOf, engineOf, inCloud, visibleClouds } from "./kinds";

const d = (cloud?: string, engine?: string) => ({ cloud, engine }) as Deployment;

describe("deployment kinds", () => {
  it("counts per cloud and treats unknowns as other / terraform", () => {
    const deploys = [d("aws"), d("aws"), d("gcp"), d("mars"), d()];
    expect(cloudCounts(deploys)).toEqual({ aws: 2, gcp: 1, azure: 0, vps: 0, kubernetes: 0, vsphere: 0, other: 2 });
    expect(cloudOf(d("mars"))).toBe("other");
    expect(engineOf(d("aws"))).toBe("terraform");
    expect(engineOf(d("aws", "pulumi"))).toBe("pulumi");
  });

  it("hides empty tabs unless asked, but keeps the active one", () => {
    const counts = cloudCounts([d("aws"), d("gcp")]);
    expect(visibleClouds(counts, "", false)).toEqual(["aws", "gcp"]);
    expect(visibleClouds(counts, "azure", false)).toEqual(["aws", "gcp", "azure"]);
    expect(visibleClouds(counts, "", true)).toHaveLength(CLOUDS.length);
  });

  it("filters by cloud, nothing when no cloud is chosen", () => {
    const deploys = [d("aws"), d("gcp")];
    expect(deploys.filter(inCloud("gcp"))).toEqual([d("gcp")]);
    expect(deploys.filter(inCloud(""))).toHaveLength(2);
  });
});
