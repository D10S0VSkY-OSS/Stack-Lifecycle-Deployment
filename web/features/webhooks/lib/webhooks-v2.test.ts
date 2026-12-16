import { afterEach, describe, expect, it, vi } from "vitest";
import { destinationOf, parseHeaders, validTemplate, variableNames, webhooksApi, type Webhook } from "./webhooks-v2";

afterEach(() => vi.unstubAllGlobals());

describe("webhooksApi", () => {
  it("creates, pauses, tests and sends again inside the workspace", async () => {
    const fetcher = vi.fn((_url: string, _init?: RequestInit) => Promise.resolve(new Response("{}")));
    vi.stubGlobal("fetch", fetcher);
    const api = webhooksApi("acme");
    await api.create({ name: "chat", topics: ["drift.detected"], destination: { kind: "webhook" }, template: null });
    await api.toggle({ id: "3", enabled: true } as Webhook);
    await api.test("3");
    await api.redeliver("3", "9");
    const base = "/api/api/v2/workspaces/acme/webhooks";
    expect(fetcher.mock.calls.map(([url, init]) => [url, init?.method])).toEqual([
      [base, "POST"],
      [`${base}/3`, "PATCH"],
      [`${base}/3/tests`, "POST"],
      [`${base}/3/deliveries/9/redeliveries`, "POST"],
    ]);
    expect(JSON.parse(String(fetcher.mock.calls[1][1]?.body))).toEqual({ enabled: false });
  });

  it("can be built before the workspace is known and refuses crafted ids", () => {
    expect(() => webhooksApi("")).not.toThrow();
    expect(() => webhooksApi("acme").path("../users")).toThrow("Invalid path id");
  });
});

it("reads variable names however they are separated", () => {
  expect(variableNames(" tag, size\n tag ,")).toEqual(["tag", "size"]);
});

it("builds a destination only when what it needs is there", () => {
  expect(destinationOf("kafka", { servers: "b:9093" })).toBeNull();
  expect(destinationOf("kafka", { servers: "b:9093", topic: "t", tls: "no" })).toEqual({
    kind: "kafka", servers: "b:9093", topic: "t", mechanism: "PLAIN", tls: false,
  });
  expect(destinationOf("webhook", { url: "https://x", headers: "no colon" })).toBeNull();
});

it("reads headers and templates as they are typed", () => {
  expect(parseHeaders("A: b:c\n\n X-Y :z")).toEqual({ A: "b:c", "X-Y": "z" });
  expect(["", '{"a": "{{event}}"}', "[1]", "{"].map(validTemplate)).toEqual([true, true, false, false]);
});
