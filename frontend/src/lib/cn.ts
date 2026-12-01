/** Joins class names, skipping falsy values. */
export function cn(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(" ");
}

type Variant = "primary" | "secondary" | "ghost" | "accent" | "danger";
type Size = "sm" | "md" | "lg";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-ink text-surface hover:opacity-90",
  secondary: "border border-line-strong bg-surface text-ink hover:bg-surface-2",
  ghost: "text-ink hover:bg-surface-2",
  accent: "bg-marigold text-ink-strong hover:brightness-95",
  danger: "border border-danger bg-surface text-danger hover:bg-danger-soft",
};

const SIZES: Record<Size, string> = {
  sm: "min-h-9 px-3 text-small",
  md: "min-h-[var(--bk-touch-target)] px-5",
  lg: "min-h-[52px] px-7 text-body-lg",
};

/** Button classes per UX_SPECIFICATION §3 (one primary ink button per view). */
export function btn(variant: Variant = "primary", size: Size = "md", extra?: string): string {
  return cn(
    "inline-flex items-center justify-center gap-2 rounded-card font-semibold transition duration-150",
    "disabled:cursor-not-allowed disabled:opacity-50 aria-disabled:pointer-events-none aria-disabled:opacity-50",
    VARIANTS[variant],
    SIZES[size],
    extra,
  );
}

export const card = "rounded-card border border-line bg-surface";
