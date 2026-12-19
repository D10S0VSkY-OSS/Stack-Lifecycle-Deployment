"use client";

import { useState } from "react";
import styles from "./stack-layers.module.css";

type T = (key: string) => string;

// Service name (shown as is) and its message key, top to bottom, as docs/editions.md lists.
const LIGHT = [
  ["web", "web"], ["api", "api"], ["worker", "worker"], ["schedule", "schedule"],
  ["remote state", "remoteState"], ["mcp", "mcp"], ["postgres", "postgres"], ["redis", "redis"],
] as const;
const PRO = [
  ...LIGHT.slice(0, 7), ["redis", "redisPro"], ["scanner", "scanner"], ["opa", "opa"],
  ["rabbitmq", "rabbitmq"],
] as const;
const EDITIONS = { light: LIGHT, pro: PRO } as const;

const TOP = 75; // centre of the first layer
const GAP = 58; // between layers
const HALF = 70; // half the height of a layer

/** The services of each edition drawn as stacked layers, a light running along the edges. */
export function StackLayers({ t }: { t: T }) {
  const [edition, setEdition] = useState<keyof typeof EDITIONS>("light");
  const layers = EDITIONS[edition];
  const height = TOP * 2 + (layers.length - 1) * GAP;
  return (
    <figure aria-label={t("hero.layers.label")} className={styles.layers}>
      <div className={styles.tabs} role="tablist">
        {(["light", "pro"] as const).map((id) => (
          <button aria-selected={edition === id} key={id} onClick={() => setEdition(id)}
            role="tab" type="button">
            {id === "light" ? "Light" : "Pro"} · {EDITIONS[id].length}
          </button>
        ))}
      </div>
      <div className={styles.stage} role="tabpanel">
        <svg aria-hidden viewBox={`0 0 400 ${height}`}>
          {layers.map((_, i) => layers.length - 1 - i).map((i) => {
            const y = TOP + i * GAP;
            const d = `M5 ${y} L200 ${y - HALF} L395 ${y} L200 ${y + HALF} Z`;
            return (
              <g key={i}>
                <path className={styles.edge} d={d} style={{ strokeOpacity: 1 - i * 0.05 }} />
                <path className={styles.glow} d={d} pathLength={100}
                  style={{ animationDelay: `${-i * 1.7}s` }} />
              </g>
            );
          })}
        </svg>
        <ol>
          {layers.map(([name, key], i) => (
            <li key={name} style={{ top: `${((TOP + i * GAP) / height) * 100}%` }}>
              <b>{name}</b>
              <span>{t(`hero.layers.${key}`)}</span>
            </li>
          ))}
        </ol>
      </div>
    </figure>
  );
}
