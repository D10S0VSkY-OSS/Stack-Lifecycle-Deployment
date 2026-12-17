import type { TechLogoName } from "@sld/ui/tech-logos";

/** Applications the API can create (its `template`); their texts are `blueprints.apps.<id>`. */
export const APPS = {
  nextjs: "nextjs",
  fastapi: "fastapi",
  node_api: "nodejs",
  static_site: "html5",
} as const satisfies Record<string, TechLogoName>;
export type AppId = keyof typeof APPS;
export const APP_IDS = Object.keys(APPS) as AppId[];
export const isApp = (name: string): name is AppId => Object.hasOwn(APPS, name);

/** Name of the repository and of the Cloud Run service; the API checks the same. */
export const APP_NAME = "[a-z]([a-z0-9\\-]{0,47}[a-z0-9])?";
