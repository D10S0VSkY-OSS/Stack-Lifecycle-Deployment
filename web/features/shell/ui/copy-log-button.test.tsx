// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { CopyLogButton } from "./copy-log-button";

afterEach(cleanup);

it("copies the whole log and says so", async () => {
  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.assign(navigator, { clipboard: { writeText } });
  render(<CopyLogButton text={"line 1\nline 2"} />);
  fireEvent.click(screen.getByRole("button"));
  await waitFor(() => expect(writeText).toHaveBeenCalledWith("line 1\nline 2"));
  expect(await screen.findByText(/copiado|copied/i)).toBeTruthy();
});
