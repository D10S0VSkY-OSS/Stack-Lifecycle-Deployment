"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { applyAppearance, rememberBoot } from "../lib/apply-appearance";
import { DEFAULT_BRANDING, logoSrc, type Branding } from "../lib/branding";
import { brandingCache } from "../lib/branding-cache";
import { brandingIssues, type BrandingIssue } from "../lib/branding-css";
import { BrandingRefused, type BrandingStore, type StoredBranding } from "../lib/branding-store";
import type { LogoProblem } from "../lib/logo";

/** Why a change was refused, or `null` when it went through. */
export type Refusal = BrandingIssue | LogoProblem | "readOnly" | "failed" | null;

/** An unsaved look, painted but never stored: `logo` overrides the saved one (null hides it). */
export type AppearancePreview = { branding: Branding; logo?: string | null };

type AppearanceApi = {
  /** What is on screen: the preview while there is one, else the saved branding. */
  branding: Branding;
  /** The workspace's saved branding, whatever is being previewed. */
  saved: Branding;
  /** The logo `<img>` source on screen, if any. */
  logoUrl: string | undefined;
  /** The workspace's branding has been fetched (forms start from it, not from the cache). */
  ready: boolean;
  /** The caller holds `branding:write`; the API checks it again on every change. */
  canEdit: boolean;
  /** Validates (WCAG AA), saves to the workspace and paints; nothing changes on a refusal. */
  save: (branding: Branding) => Promise<Refusal>;
  uploadLogo: (file: Blob) => Promise<Refusal>;
  removeLogo: () => Promise<Refusal>;
  /** The active workspace's store (null: none, e.g. outside the signed-in app). */
  connect: (store: BrandingStore | null) => void;
  /** Paints a draft at once without saving it; null goes back to the saved branding. */
  preview: (draft: AppearancePreview | null) => void;
};

const nothing = async () => "readOnly" as const;
const AppearanceContext = createContext<AppearanceApi>({
  branding: DEFAULT_BRANDING,
  saved: DEFAULT_BRANDING,
  logoUrl: undefined,
  ready: false,
  canEdit: false,
  save: nothing,
  uploadLogo: nothing,
  removeLogo: nothing,
  connect: () => undefined,
  preview: () => undefined,
});

export const useAppearance = () => useContext(AppearanceContext);

/** API error codes → what the screen says. */
const REFUSALS: Record<string, Refusal> = {
  LOW_CONTRAST: "textContrast",
  LOW_SIDEBAR_CONTRAST: "sidebarContrast",
  LOGO_TYPE: "type",
  LOGO_TOO_LARGE: "size",
  LOGO_UNREADABLE: "decode",
  PERMISSION_DENIED: "readOnly",
};

async function attempt(change: () => Promise<StoredBranding>, done: (s: StoredBranding) => void) {
  try {
    done(await change());
    return null;
  } catch (error) {
    if (error instanceof BrandingRefused) return REFUSALS[error.code] ?? "failed";
    return "failed";
  }
}

/** The custom platform name in the tab title; Next writes its own title after hydration and
 * on navigation, so the name is put back whenever the title changes. */
function useDocumentTitle(name: string | undefined) {
  useEffect(() => {
    if (!name) return;
    const apply = () => {
      if (document.title !== name) document.title = name;
    };
    apply();
    const observer = new MutationObserver(apply);
    observer.observe(document.head, { childList: true, subtree: true, characterData: true });
    return () => observer.disconnect();
  }, [name]);
}

/** The cached branding at once, then the workspace's own once a store is connected. */
function useStoredBranding() {
  const [store, connect] = useState<BrandingStore | null>(null);
  const [stored, setStored] = useState<StoredBranding & { ready: boolean } | null>(null);
  const keep = useCallback((next: StoredBranding) => {
    setStored({ ...next, ready: true });
    brandingCache(localStorage).save(next.branding);
  }, []);
  useEffect(() => {
    setStored({ branding: brandingCache(localStorage).load(), canEdit: false, ready: false });
  }, []);
  useEffect(() => {
    if (!store) return;
    // Another workspace: nothing is editable, and no form keeps the old one's values,
    // until its own branding answers.
    setStored((prev) => prev && { ...prev, canEdit: false, ready: false });
    let live = true; // a late answer from the previous workspace is dropped
    void attempt(() => store.load(), (next) => live && keep(next));
    return () => {
      live = false;
    };
  }, [store, keep]);
  return { store, connect, stored, keep };
}

export function AppearanceProvider({ children }: { children: ReactNode }) {
  const { store, connect, stored, keep } = useStoredBranding();
  const [draft, preview] = useState<AppearancePreview | null>(null);
  const saved = stored?.branding ?? DEFAULT_BRANDING;
  const branding = draft?.branding ?? saved;
  // Another workspace never inherits a draft of the previous one.
  useEffect(() => preview(null), [store]);
  useEffect(() => {
    // A draft is painted, never remembered: a reload shows the saved branding.
    if (draft) applyAppearance(draft.branding);
    // Until the cache is read the init script's paint stays; the default never overwrites it.
    else if (stored) rememberBoot(applyAppearance(stored.branding), localStorage);
  }, [draft, stored]);
  useDocumentTitle(branding.name);
  const logoUrl = draft?.logo === undefined ? logoSrc(branding) : (draft.logo ?? undefined);
  const api = useMemo<AppearanceApi>(() => {
    const canEdit = Boolean(store && stored?.canEdit);
    const change = (run: (s: BrandingStore) => Promise<StoredBranding>) =>
      store && canEdit ? attempt(() => run(store), keep) : nothing();
    return {
      branding,
      saved,
      logoUrl,
      preview,
      ready: Boolean(stored?.ready),
      canEdit,
      connect,
      save: async (next) => brandingIssues(next)[0] ?? change((s) => s.save(next)),
      uploadLogo: (file) => change((s) => s.uploadLogo(file)),
      removeLogo: () => change((s) => s.removeLogo()),
    };
  }, [branding, saved, logoUrl, store, stored, connect, keep]);
  return <AppearanceContext.Provider value={api}>{children}</AppearanceContext.Provider>;
}
