"use client";

import { Moon, Sun } from "lucide-react";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { IconButton } from "./icon-button";
import { THEME_STORAGE_KEY } from "./theme-presets";

export { THEME_STORAGE_KEY };

type Theme = "light" | "dark";
const ThemeContext = createContext<{ theme: Theme; setTheme: (t: Theme) => void }>({
  theme: "light",
  setTheme: () => {},
});

export function ThemeProvider({ defaultTheme = "light", children }: { defaultTheme?: Theme | "system"; children: ReactNode }) {
  // null until the saved choice is read, so the first render never overwrites it.
  const [saved, setTheme] = useState<Theme | null>(null);
  const theme = saved ?? "light";
  useEffect(() => {
    const saved = localStorage.getItem(THEME_STORAGE_KEY) as Theme | null;
    const system = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    setTheme(saved ?? (defaultTheme === "system" ? system : defaultTheme));
  }, [defaultTheme]);
  useEffect(() => {
    if (!saved) return;
    document.documentElement.dataset.theme = saved;
    localStorage.setItem(THEME_STORAGE_KEY, saved);
  }, [saved]);
  return <ThemeContext.Provider value={{ theme, setTheme }}>{children}</ThemeContext.Provider>;
}

/** Light/dark switch; `label` names it (the app passes its own language). */
export function ThemeToggle({ label, className }: { label?: (next: "light" | "dark") => string; className?: string }) {
  const { theme, setTheme } = useContext(ThemeContext);
  const next = theme === "dark" ? "light" : "dark";
  return (
    <IconButton
      className={className}
      icon={theme === "dark" ? <Sun size={18} strokeWidth={1.75} /> : <Moon size={18} strokeWidth={1.75} />}
      label={label ? label(next) : `Switch to ${next} theme`}
      onClick={() => setTheme(next)}
      variant="outline"
    />
  );
}

/** The mode on screen and its setter, for callers that switch it themselves (the assistant). */
export const useTheme = () => useContext(ThemeContext);

/** The light/dark mode on screen, for previews that render a theme of their own. */
export const useThemeMode = (): Theme => useContext(ThemeContext).theme;
