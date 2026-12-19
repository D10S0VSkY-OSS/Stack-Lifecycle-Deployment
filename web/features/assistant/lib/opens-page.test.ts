// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import { opensPage } from "./opens-page";

function click(html: string, keys = {}) {
  document.body.innerHTML = html;
  const target = document.querySelector("b, a, button");
  return opensPage({ target, button: 0, metaKey: false, ctrlKey: false, shiftKey: false, ...keys });
}

describe("opensPage", () => {
  it("is true for a link of the app, also from inside it", () => {
    expect(click('<a href="/integrations">x</a>')).toBe(true);
    expect(click('<a href="/deploys/3"><b>x</b></a>')).toBe(true);
  });
  it("is false when the page behind does not change", () => {
    expect(click('<a href="https://github.com/x">x</a>')).toBe(false);
    expect(click('<a href="/docs" target="_blank">x</a>')).toBe(false);
    expect(click('<a href="/integrations">x</a>', { ctrlKey: true })).toBe(false);
    expect(click("<button>x</button>")).toBe(false);
  });
});
