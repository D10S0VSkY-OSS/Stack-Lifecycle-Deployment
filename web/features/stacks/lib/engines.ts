import { ENGINE_NAMES } from "@sld/ui/engine-badge";
import { IAC_TYPES, type IacType } from "./engine-options";

/** How an engine is named; its mark is EngineMark of @sld/ui/engine-badge. */
export type EngineLook = { name: string };

export const ENGINES: Record<IacType, EngineLook> = Object.fromEntries(
  IAC_TYPES.map((type) => [type, { name: ENGINE_NAMES[type] }]),
) as Record<IacType, EngineLook>;

/** The look of a stored engine; an unknown or empty one reads as Terraform, the API default. */
export function engineLook(iacType: string | null | undefined): EngineLook {
  return (IAC_TYPES as readonly string[]).includes(iacType ?? "")
    ? ENGINES[iacType as IacType]
    : ENGINES.terraform;
}
