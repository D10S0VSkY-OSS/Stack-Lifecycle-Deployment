import { describe, expect, it } from "vitest";
import { LOGO_MAX_BYTES, logoProblem } from "./logo";

const PNG = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];
const file = (bytes: number[], type: string, size = bytes.length) => {
  const body = new Uint8Array(size);
  body.set(bytes);
  return new Blob([body], { type });
};

describe("logoProblem", () => {
  it("accepts PNG, JPEG and WebP by type and content", async () => {
    expect(await logoProblem(file(PNG, "image/png"))).toBeNull();
    expect(await logoProblem(file([0xff, 0xd8, 0xff, 0xe0], "image/jpeg"))).toBeNull();
    const webp = [..."RIFF"].map((c) => c.charCodeAt(0)).concat([0, 0, 0, 0], [..."WEBP"].map((c) => c.charCodeAt(0)));
    expect(await logoProblem(file(webp, "image/webp"))).toBeNull();
  });

  it("refuses other types, SVG included", async () => {
    expect(await logoProblem(file([0x3c, 0x73, 0x76, 0x67], "image/svg+xml"))).toBe("type");
    expect(await logoProblem(file([0x47, 0x49, 0x46, 0x38], "image/gif"))).toBe("type");
  });

  it("refuses a file whose content does not match its declared type", async () => {
    expect(await logoProblem(file([0x3c, 0x73, 0x76, 0x67], "image/png"))).toBe("type");
  });

  it("refuses anything over 2 MB", async () => {
    expect(await logoProblem(file(PNG, "image/png", LOGO_MAX_BYTES + 1))).toBe("size");
    expect(await logoProblem(file(PNG, "image/png", LOGO_MAX_BYTES))).toBeNull();
  });
});
