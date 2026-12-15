import type { Branding } from "./branding";

/** A workspace's branding as its store holds it, and whether the caller may change it. */
export type StoredBranding = { branding: Branding; canEdit: boolean };

/** Where a workspace's appearance is kept (port; the API adapter is the real one). */
export interface BrandingStore {
  load(): Promise<StoredBranding>;
  /** Everything but the logo, which has its own calls. */
  save(branding: Branding): Promise<StoredBranding>;
  uploadLogo(file: Blob): Promise<StoredBranding>;
  removeLogo(): Promise<StoredBranding>;
}

/** The store said no: `code` is the API's error code (`LOW_CONTRAST`, `LOGO_TYPE`…). */
export class BrandingRefused extends Error {
  constructor(readonly code: string) {
    super(`branding refused: ${code}`);
    this.name = "BrandingRefused";
  }
}
