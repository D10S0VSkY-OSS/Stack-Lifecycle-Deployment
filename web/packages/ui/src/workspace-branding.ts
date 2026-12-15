/**
 * Quick picks of the brand customisation panel (ported from the kiboUP devportal
 * `workspace-branding.ts`). They are shortcuts, not the list of valid values: any 6-digit
 * hex is accepted through `normalizeWorkspaceColor`. Pure module, no React.
 */
export const PRIMARY_COLORS = ["#1F2937", "#111111", "#5B21B6", "#0A2A52"] as const;
export const ACCENT_COLORS = ["#7C3AED", "#F59E0B", "#0EA5E9", "#1B998B"] as const;
export const BACKGROUND_COLORS = ["#F5F8FB", "#FFFFFF", "#F8F9FA", "#F5F2EA"] as const;
export const TEXT_COLORS = ["#262B40", "#111111", "#212529", "#1F2A24"] as const;

/** Sidebar gradients, top stop first. */
export const SIDEBAR_GRADIENTS = [
  { top: "#7A0F4A", bottom: "#3B0626" },
  { top: "#4A1D3F", bottom: "#24101F" },
  { top: "#5B21B6", bottom: "#2E1065" },
  { top: "#1F2937", bottom: "#111827" },
  { top: "#0E4D6E", bottom: "#082F45" },
  { top: "#14532D", bottom: "#052E16" },
] as const;

const HEX_COLOR_RE = /^#[0-9A-F]{6}$/;

/** Upper-case `#RRGGBB`, or `null` for anything else: fail-closed, never "corrected". */
export function normalizeWorkspaceColor(value: string | null | undefined): string | null {
  if (!value) return null;
  const upper = value.trim().toUpperCase();
  return HEX_COLOR_RE.test(upper) ? upper : null;
}
