import { describe, expect, it } from "vitest";
import index from "./gallery.json";
import { galleryLabel, galleryUrl, isGalleryPath, searchGallery, type GalleryIndex } from "./gallery";

describe("gallery", () => {
  it("accepts only paths inside the gallery", () => {
    expect(isGalleryPath("/static/assets/img/gallery/AWS/Compute/Amazon-EC2.svg")).toBe(true);
    expect(isGalleryPath("/static/assets/img/gallery/GCP/ai_hub.svg")).toBe(true);
    for (const bad of [
      "https://evil.example/x.svg", "/static/assets/img/gallery/../../x.svg", "aws.svg",
      "/static/assets/img/gallery/AWS/x.png", "/static/assets/img/gallery/AWS/x.svg\n", null,
    ]) expect(isGalleryPath(bad)).toBe(false);
  });

  it("every indexed image is a valid path", () => {
    const all = (["AWS", "Azure", "GCP", "Custom"] as const).flatMap((f) => searchGallery(index as GalleryIndex, f, ""));
    expect(all.length).toBeGreaterThan(1000);
    expect(all.every((item) => isGalleryPath(item.path))).toBe(true);
  });

  it("searches by name and category", () => {
    const found = searchGallery(index as GalleryIndex, "AWS", "queue");
    expect(found.some((item) => item.label === "Amazon Simple Queue Service SQS")).toBe(true);
  });

  it("escapes each segment and labels files", () => {
    expect(galleryUrl("/a/b & c/d e.svg")).toBe("/a/b%20%26%20c/d%20e.svg");
    expect(galleryLabel("AWS-Elemental-Link.svg")).toBe("AWS Elemental Link");
  });
});
