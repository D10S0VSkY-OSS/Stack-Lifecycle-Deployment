"use client";

import { useEffect, useState } from "react";
import { useAppearance, type Refusal } from "../ui/appearance-provider";
import { logoSrc, type Branding } from "./branding";
import { brandingIssues } from "./branding-css";

/** A logo picked but not uploaded yet (with its local preview), or the saved one removed. */
type PendingLogo = { file: Blob; url: string } | "remove" | null;

const same = (a: Branding, b: Branding) => JSON.stringify(a) === JSON.stringify(b);

/**
 * The workspace branding as a draft: every change is painted at once through the
 * provider's preview and nothing reaches the API until `commit`. Unmounting (closing the
 * drawer, by any way) drops the preview, so the saved branding comes back.
 */
export function useBrandingDraft() {
  const { saved, canEdit, preview, save, uploadLogo, removeLogo } = useAppearance();
  const [branding, setBranding] = useState<Branding>(saved);
  const [logo, setLogo] = useState<PendingLogo>(null);
  const logoUrl = logo === "remove" ? null : logo?.url;

  useEffect(() => preview({ branding, logo: logoUrl }), [branding, logoUrl, preview]);
  useEffect(() => () => preview(null), [preview]);
  // The local preview of a picked logo is freed once it is replaced or the draft ends.
  useEffect(() => () => (logo && logo !== "remove" ? URL.revokeObjectURL(logo.url) : undefined), [logo]);

  const pickLogo = (file: Blob) => setLogo({ file, url: URL.createObjectURL(file) });
  const issues = brandingIssues(branding);
  const changed = !same(branding, saved) || logo !== null;

  /** Saves what changed: the branding, then the logo. Stops at the first refusal. */
  async function commit(): Promise<Refusal> {
    if (!canEdit || !changed) return null;
    const refusal = issues[0] ?? (same(branding, saved) ? null : await save(branding));
    if (refusal) return refusal;
    const logoRefusal =
      logo === "remove" ? await removeLogo() : logo ? await uploadLogo(logo.file) : null;
    if (!logoRefusal) setLogo(null);
    return logoRefusal;
  }

  function discard() {
    setBranding(saved);
    setLogo(null);
  }

  const set = (patch: Partial<Branding>) => setBranding((current) => ({ ...current, ...patch }));
  return {
    branding,
    set,
    /** Back to the preset's own look, keeping the preset and the logo. */
    reset: () => setBranding((current) => ({ preset: current.preset, logo: current.logo })),
    /** The logo as it will be: the one just picked, none if removed, else the saved one. */
    logoSrc: logo === "remove" ? undefined : (logo?.url ?? logoSrc(branding)),
    pickLogo,
    removeLogo: () => setLogo("remove"),
    issues,
    changed,
    commit,
    discard,
  };
}
