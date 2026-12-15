import { DEFAULT_PRESET, THEME_PRESETS, THEME_STORAGE_KEY } from "@sld/ui/theme-presets";
import { APPEARANCE_BOOT_KEY, BRANDING_STYLE_ID } from "./apply-appearance";

/**
 * Inline `<head>` script that sets light/dark, the preset and the customisation stylesheet
 * before the first paint (no flash). The preset is checked against the known list and the
 * stylesheet goes in through `textContent`, never as HTML.
 */
export function appearanceInitScript(): string {
  const presets = JSON.stringify(THEME_PRESETS);
  return (
    "(function(){try{var d=document.documentElement,s=localStorage;" +
    `var t=s.getItem(${JSON.stringify(THEME_STORAGE_KEY)});` +
    'd.setAttribute("data-theme",t==="dark"?"dark":"light");' +
    `var b=JSON.parse(s.getItem(${JSON.stringify(APPEARANCE_BOOT_KEY)})||"null")||{};` +
    `d.setAttribute("data-flavor",${presets}.indexOf(b.flavor)>=0?b.flavor:${JSON.stringify(DEFAULT_PRESET)});` +
    'if(typeof b.css==="string"&&b.css){var e=document.createElement("style");' +
    `e.id=${JSON.stringify(BRANDING_STYLE_ID)};e.textContent=b.css;document.head.appendChild(e);}` +
    "}catch(e){}})();"
  );
}
