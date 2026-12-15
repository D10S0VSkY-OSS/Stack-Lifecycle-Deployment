// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LocaleProvider } from "@/lib/i18n-client";
import { BrandSpinner } from "./brand-spinner";

describe("BrandSpinner", () => {
  it("names itself in the app's language", () => {
    render(
      <LocaleProvider initial="de">
        <BrandSpinner />
      </LocaleProvider>,
    );
    expect(screen.getByRole("status").getAttribute("aria-label")).toBe("Wird geladen…");
  });

  it("stays decorative with an empty label", () => {
    const { container } = render(<BrandSpinner label="" />);
    expect(screen.queryByRole("status")).toBeNull();
    expect(container.querySelector("[aria-hidden]")).not.toBeNull();
  });
});
