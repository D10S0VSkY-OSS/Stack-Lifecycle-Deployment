import { useTranslations } from "@/lib/i18n-client";
import { drawing, HEIGHT, WIDTH } from "../../lib/drawing";
import type { Steps } from "../../types";
import { KIND_ICON } from "../builder/kinds";
import styles from "./flow-cover.module.css";

const LEGIBLE = 36; // below this tile size the names would run into each other

/** The workflow drawn small: an icon per step and the lines between them. Decorative. */
export function FlowCover({ steps }: { steps: Steps }) {
  const t = useTranslations("workflowList");
  const { steps: drawn, lines, tile } = drawing(steps);
  const icon = tile * 0.42;
  return (
    <svg aria-hidden className={styles.cover} viewBox={`0 0 ${WIDTH} ${HEIGHT}`}>
      {lines.map((line) => (
        <path className={styles.line} d={line.path} data-when={line.when} key={line.id} />
      ))}
      {drawn.map(({ key, kind, environment, x, y }) => {
        const Icon = KIND_ICON[kind];
        return (
          <g className={styles.step} data-kind={kind} key={key}>
            <rect height={tile} rx={tile * 0.22} width={tile} x={x - tile / 2} y={y - tile / 2} />
            <Icon height={icon} strokeWidth={1.75} width={icon} x={x - icon / 2} y={y - icon / 2} />
            {tile >= LEGIBLE ? (
              <text x={x} y={y + tile / 2 + 16}>
                {environment ?? t(`kinds.${kind}`)}
              </text>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}
