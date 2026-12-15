import { describe, expect, it } from "vitest";
import { NoticeSchema } from "../contracts";
import { evidenceHref, noticeDrivers } from "./notice-text";

const notice = (facts: Record<string, unknown>) =>
  NoticeSchema.parse({ id: 1, kind: "cost_spike", title: "Spend up", facts });

describe("notice payloads", () => {
  it("accept unknown kinds and missing optional fields", () => {
    const parsed = NoticeSchema.parse({ id: "n", kind: "brand_new", title: "Hi", severity: "?" });
    expect(parsed).toMatchObject({ kind: "brand_new", severity: "info", state: "unread" });
  });

  it("read the drivers when present and nothing otherwise", () => {
    const drivers = [{ name: "aws_instance.web", delta: 120 }];
    expect(noticeDrivers(notice({ drivers }))).toEqual([
      { name: "aws_instance.web", delta: "120" },
    ]);
    expect(noticeDrivers(notice({ drivers: "nope" }))).toEqual([]);
  });
});

describe("evidenceHref", () => {
  it("keeps links inside the web", () => {
    expect(evidenceHref("/deploys/42")).toBe("/deploys/42");
    expect(evidenceHref("stacks")).toBe("/stacks");
    expect(evidenceHref("/deployments/42")).toBe("/deploys/42");
    expect(evidenceHref("/stacks/web-app")).toBe("/stacks");
    expect(evidenceHref("/policies/3")).toBe("/policies");
    expect(evidenceHref("https://evil.example")).toBeNull();
    expect(evidenceHref("//evil.example/deploys")).toBeNull();
  });
});
