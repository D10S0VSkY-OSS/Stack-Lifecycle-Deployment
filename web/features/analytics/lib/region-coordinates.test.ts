import { describe, expect, it } from "vitest";
import { KNOWN_REGIONS, PLACE_POINTS, regionPoint } from "./region-coordinates";

describe("region coordinates", () => {
  it("places every known region on the globe", () => {
    expect(KNOWN_REGIONS.length).toBeGreaterThan(100);
    for (const region of KNOWN_REGIONS) expect(regionPoint(region)).not.toBeNull();
    for (const [lon, lat] of PLACE_POINTS) {
      expect(Math.abs(lon)).toBeLessThanOrEqual(180);
      expect(Math.abs(lat)).toBeLessThanOrEqual(90);
    }
  });

  it("knows the demo regions and leaves unknown ones off the map", () => {
    expect(regionPoint("us-east-1")).toEqual([-77.5, 39.0]);
    expect(regionPoint("eu-west-1")).toEqual([-6.3, 53.3]);
    expect(regionPoint("ap-south-1")).toEqual([72.9, 19.1]);
    expect(regionPoint("unknown")).toBeNull();
    expect(regionPoint("constructor")).toBeNull();
  });
});
