import { Inter, Inter_Tight, JetBrains_Mono, Montserrat, Source_Serif_4 } from "next/font/google";

/** Self-hosted at build time: the browser never calls a font CDN. */
const sans = Inter({ subsets: ["latin"], variable: "--font-face-sans", display: "swap" });
const display = Source_Serif_4({
  subsets: ["latin"],
  weight: ["600", "700"],
  variable: "--font-face-display",
  display: "swap",
});
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-face-mono", display: "swap" });

/** kiboUP headings and a typography choice; not preloaded, fetched only when shown. */
const montserrat = Montserrat({
  subsets: ["latin"],
  weight: ["600", "700"],
  variable: "--font-face-montserrat",
  display: "swap",
  preload: false,
});

/** The Minimal theme's face (light headings, tracked labels); fetched only when shown. */
const tight = Inter_Tight({
  subsets: ["latin"],
  weight: ["300", "400", "500", "600"],
  variable: "--font-face-tight",
  display: "swap",
  preload: false,
});

export const fontVariables = [
  sans.variable,
  display.variable,
  mono.variable,
  montserrat.variable,
  tight.variable,
].join(" ");
