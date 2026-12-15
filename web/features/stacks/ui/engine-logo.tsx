import { EngineMark } from "@sld/ui/engine-badge";
import { engineLook } from "../lib/engines";

/** Decorative mark of an engine; the engine's name is always written next to it. */
export function EngineLogo({ iacType, size = 18 }: { iacType: string | null | undefined; size?: number }) {
  return <EngineMark engine={iacType} size={size} />;
}

/** Logo, name and version of a stack's engine, for lists and summaries. */
export function EngineTag({ iacType, version }: { iacType: string | null | undefined; version?: string | null }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-sm">
      <EngineLogo iacType={iacType} size={16} />
      <span>{engineLook(iacType).name}</span>
      {version ? <span className="text-muted-foreground">{version}</span> : null}
    </span>
  );
}
