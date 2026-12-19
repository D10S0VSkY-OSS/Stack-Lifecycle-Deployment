import { describe, expect, it } from "vitest";
import { isSearchShortcut } from "./search-shortcut";

const key = (k: Partial<KeyboardEvent>) => ({ key: "k", ctrlKey: false, metaKey: false, altKey: false, shiftKey: false, ...k });

describe("isSearchShortcut", () => {
  it("takes Ctrl+K and ⌘K, with caps lock too", () => {
    expect(isSearchShortcut(key({ ctrlKey: true }))).toBe(true);
    expect(isSearchShortcut(key({ metaKey: true, key: "K" }))).toBe(true);
  });
  it("leaves plain k, other letters and other combinations alone", () => {
    expect(isSearchShortcut(key({}))).toBe(false);
    expect(isSearchShortcut(key({ ctrlKey: true, key: "j" }))).toBe(false);
    expect(isSearchShortcut(key({ ctrlKey: true, shiftKey: true }))).toBe(false);
  });
});
