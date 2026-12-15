// @vitest-environment jsdom
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { isSameOriginPath, Markdown } from "./markdown";

afterEach(cleanup);

describe("agent markdown", () => {
  it("never renders images and never links outside the app", () => {
    const { container } = render(
      <Markdown>
        {"![x](https://evil/?d=secret) [y](https://evil) https://evil/auto [ok](/deploys/7)"}
      </Markdown>,
    );
    expect(container.querySelector("img")).toBeNull();
    const links = [...container.querySelectorAll("a")].map((a) => a.getAttribute("href"));
    expect(links).toEqual(["/deploys/7"]);
    expect(container.innerHTML).not.toContain('evil/?d=secret"');
  });

  it("accepts only same-origin paths", () => {
    expect(isSameOriginPath("/stacks")).toBe(true);
    for (const href of ["//evil", "https://evil", "javascript:alert(1)", "/\\evil", undefined]) {
      expect(isSameOriginPath(href)).toBe(false);
    }
  });
});
