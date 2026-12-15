import { DEFAULT_PRESET, THEME_PRESETS } from "@sld/ui/theme-presets";
import { z } from "zod";

/**
 * What a workspace customises: its preset, logo, name, colours, heading face and sidebar
 * gradient. Every field but the preset is optional: absent means "the preset's own".
 */
export const PLATFORM_NAME_MAX = 40;

/** Faces already self-hosted by `app/fonts.ts`; `theme` keeps the preset's. */
export const BRAND_FONTS = {
  inter: 'var(--font-face-sans, "Inter"), ui-sans-serif, system-ui, sans-serif',
  montserrat: 'var(--font-face-montserrat, "Montserrat"), ui-sans-serif, system-ui, sans-serif',
  serif: 'var(--font-face-display, "Source Serif 4"), ui-serif, Georgia, serif',
  mono: 'var(--font-face-mono, "JetBrains Mono"), ui-monospace, monospace',
} as const;
export type BrandFont = keyof typeof BRAND_FONTS;

const Hex = z.string().regex(/^#[0-9A-F]{6}$/);

export const BrandingSchema = z.object({
  preset: z.enum(THEME_PRESETS).catch(DEFAULT_PRESET),
  name: z.string().trim().min(1).max(PLATFORM_NAME_MAX).optional(),
  // The API's own logo route (bytes checked and redrawn there), never an outside URL.
  logo: z
    .string()
    .regex(/^\/api\/v2\/workspaces\/[A-Za-z0-9-]+\/branding\/logo\?v=[0-9a-f]{8}$/)
    .optional(),
  primary: Hex.optional(),
  accent: Hex.optional(),
  background: Hex.optional(),
  text: Hex.optional(),
  font: z.enum(Object.keys(BRAND_FONTS) as [BrandFont, ...BrandFont[]]).optional(),
  sidebarTop: Hex.optional(),
  sidebarBottom: Hex.optional(),
});
export type Branding = z.infer<typeof BrandingSchema>;

export const DEFAULT_BRANDING: Branding = { preset: DEFAULT_PRESET };

/** Back to the preset's own look, keeping the chosen preset. */
export const resetCustomisation = (branding: Branding): Branding => ({ preset: branding.preset });

/** The `<img>` source: the API path through the BFF proxy (which adds the session). */
export const logoSrc = (branding: Branding) => (branding.logo ? `/api${branding.logo}` : undefined);

/** A stored value that fails validation falls back to the default: never applied half-checked. */
export function parseBranding(value: unknown): Branding {
  const parsed = BrandingSchema.safeParse(value);
  return parsed.success ? parsed.data : DEFAULT_BRANDING;
}
