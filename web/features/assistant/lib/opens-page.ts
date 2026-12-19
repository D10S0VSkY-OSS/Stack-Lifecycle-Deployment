type Click = Pick<MouseEvent, "button" | "metaKey" | "ctrlKey" | "shiftKey"> & { target: unknown };

/** Whether a click opens a page of the app in this tab. */
export function opensPage(event: Click): boolean {
  if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey) return false;
  const link = (event.target as Element).closest?.("a[href]");
  return Boolean(link?.getAttribute("href")?.startsWith("/")) && !link?.hasAttribute("target");
}
