import type { ButtonHTMLAttributes, ReactNode } from "react";

export type IconButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  /** Accessible name; the button only shows an icon. */
  label: string;
  icon: ReactNode;
  variant?: "ghost" | "outline" | "secondary" | "default";
  size?: "default" | "small";
};

export function IconButton({
  label,
  icon,
  variant = "ghost",
  size,
  className,
  type = "button",
  ...props
}: IconButtonProps) {
  const classes = [
    "sld-btn",
    `sld-btn-${variant}`,
    "sld-icon-btn",
    size === "small" && "sld-btn-sm",
    className,
  ]
    .filter(Boolean)
    .join(" ");
  return (
    <button type={type} aria-label={label} title={label} className={classes} {...props}>
      {icon}
    </button>
  );
}
