// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ConfirmDialog } from "./confirm-dialog";

afterEach(cleanup);

describe("ConfirmDialog typeToConfirm", () => {
  it("enables confirm only when the exact name is typed", () => {
    const onConfirm = vi.fn();
    render(
      <ConfirmDialog cancelLabel="Cancel" confirmLabel="Destroy" onCancel={() => {}} onConfirm={onConfirm} open
        title="Destroy?" typeToConfirm={{ text: "orders", label: "Type orders" }}>
        body
      </ConfirmDialog>,
    );
    const button = screen.getByRole("button", { name: "Destroy", hidden: true });
    const field = screen.getByLabelText("Type orders");
    expect(button).toHaveProperty("disabled", true);
    fireEvent.change(field, { target: { value: "Orders" } });
    expect(button).toHaveProperty("disabled", true);
    fireEvent.change(field, { target: { value: "orders" } });
    expect(button).toHaveProperty("disabled", false);
    fireEvent.click(button);
    expect(onConfirm).toHaveBeenCalledOnce();
  });
});
