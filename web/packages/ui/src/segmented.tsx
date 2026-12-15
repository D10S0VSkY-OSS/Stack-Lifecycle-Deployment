import type { ReactNode } from "react";

export type SegmentOption = { id: string; label: ReactNode };

/** A small switch between views (board / list); each option is a pressed toggle. */
export function SegmentedControl({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: SegmentOption[];
  value: string;
  onChange: (id: string) => void;
}) {
  return (
    <div aria-label={label} className="sld-tabs" role="group">
      {options.map((option) => (
        <button
          aria-pressed={option.id === value}
          className="sld-tab"
          key={option.id}
          onClick={() => onChange(option.id)}
          type="button"
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

/** A filter toggle shown as a chip; pressed when the filter applies. */
export function Chip({
  pressed,
  onPressedChange,
  icon,
  children,
}: {
  pressed: boolean;
  onPressedChange: (pressed: boolean) => void;
  icon?: ReactNode;
  children: ReactNode;
}) {
  return (
    <button
      aria-pressed={pressed}
      className="sld-chip"
      onClick={() => onPressedChange(!pressed)}
      type="button"
    >
      {icon}
      {children}
    </button>
  );
}
