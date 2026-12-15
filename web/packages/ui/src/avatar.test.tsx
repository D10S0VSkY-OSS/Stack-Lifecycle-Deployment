// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { Avatar } from "./avatar";

afterEach(cleanup);

describe("Avatar", () => {
  it("draws only the initials without a photo", () => {
    const { container } = render(<Avatar name="Ana Ruiz" />);
    expect(screen.getByRole("img", { name: "Ana Ruiz" }).textContent).toBe("AR");
    expect(container.querySelector("img")).toBeNull();
  });

  it("lays the photo over the initials and drops it when it fails", () => {
    const { container, rerender } = render(<Avatar name="Ana Ruiz" src="/api/v2/me/avatar" />);
    const photo = container.querySelector("img");
    expect(photo?.getAttribute("alt")).toBe("");
    fireEvent.error(photo!);
    expect(container.querySelector("img")).toBeNull();
    expect(screen.getByRole("img", { name: "Ana Ruiz" }).textContent).toBe("AR");
    rerender(<Avatar name="Ana" src="/api/v2/me/avatar" />);
    expect(container.querySelector("img")).toBeNull(); // not asked again
  });
});
