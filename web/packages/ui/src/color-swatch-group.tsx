"use client";

import { useId } from "react";
import styles from "./color-swatch-group.module.css";

export type ColorSwatchOption = {
  value: string;
  /** Accessible name; the value itself is announced when absent. */
  label?: string;
  /** CSS background of the dot when it is not the value itself (a gradient). */
  swatch?: string;
};

export type ColorSwatchGroupProps = {
  /** Accessible name of the whole group ("Color principal"). */
  label: string;
  options: readonly ColorSwatchOption[];
  value?: string;
  onValueChange: (value: string) => void;
  /** Adds a free colour picker after the presets, named by this label. */
  customLabel?: string;
};

/**
 * Pick one colour from quick presets, drawn as dots: native radios (arrow keys, one tab
 * stop), ported from the devportal ColorSwatchGroup without Radix.
 */
export function ColorSwatchGroup(props: ColorSwatchGroupProps) {
  const { label, options, value, onValueChange, customLabel } = props;
  const name = useId();
  const isPreset = options.some((option) => option.value === value);
  return (
    <div aria-label={label} className={styles.group} role="radiogroup">
      {options.map((option) => (
        <label className={styles.item} key={option.value} title={option.label ?? option.value}>
          <input
            aria-label={option.label ?? option.value}
            checked={option.value === value}
            className={styles.input}
            name={name}
            onChange={() => onValueChange(option.value)}
            type="radio"
            value={option.value}
          />
          <span className={styles.dot} style={{ background: option.swatch ?? option.value }} />
        </label>
      ))}
      {customLabel ? (
        <label className={styles.item} title={customLabel}>
          <input
            aria-label={customLabel}
            className={styles.input}
            data-selected={Boolean(value) && !isPreset}
            onChange={(event) => onValueChange(event.target.value.toUpperCase())}
            type="color"
            value={value && /^#[0-9a-f]{6}$/i.test(value) ? value : "#000000"}
          />
          <span
            className={`${styles.dot} ${styles.custom}`}
            style={value && !isPreset ? { background: value } : undefined}
          />
        </label>
      ) : null}
    </div>
  );
}
