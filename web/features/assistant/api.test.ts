import { describe, expect, it } from "vitest";
import { assistantApi } from "./api";

describe("assistantApi", () => {
  it("builds without a workspace (first server render) and only fails when called", async () => {
    const api = assistantApi("");
    await expect(api.unreadNotices()).rejects.toThrow();
  });
});
