import { Search } from "lucide-react";
import type { InputHTMLAttributes } from "react";
import styles from "./controls.module.css";

/** A search input with its magnifier; `label` names it for screen readers. */
export function SearchField({
  label,
  className,
  ...props
}: InputHTMLAttributes<HTMLInputElement> & { label: string }) {
  return (
    <span className={[styles.search, className].filter(Boolean).join(" ")}>
      <Search aria-hidden className={styles.searchIcon} size={16} />
      <input aria-label={label} className="sld-input" type="search" {...props} />
    </span>
  );
}
