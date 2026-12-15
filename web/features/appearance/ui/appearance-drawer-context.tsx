"use client";

import { usePathname } from "next/navigation";
import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import { AppearanceDrawer } from "./appearance-drawer";

const OpenDrawer = createContext<() => void>(() => undefined);

/** Opens the appearance drawer from anywhere in the app (settings, the user menu). */
export const useOpenAppearance = () => useContext(OpenDrawer);

/** Holds the drawer; it belongs to the page it was opened on, so leaving that page closes
 * it, and with it the unsaved draft. */
export function AppearanceDrawerProvider({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [openOn, setOpenOn] = useState<string | null>(null);
  const show = useCallback(() => setOpenOn(pathname), [pathname]);
  return (
    <OpenDrawer.Provider value={show}>
      {children}
      <AppearanceDrawer onClose={() => setOpenOn(null)} open={openOn === pathname} />
    </OpenDrawer.Provider>
  );
}
