"use client";

import { useEffect, useRef, useState } from "react";

import { cn } from "@/lib/cn";

import { Icon } from "./Icon";

/**
 * Modal / bottom sheet (UX_SPECIFICATION §4): focus moves in, Esc closes, focus returns.
 * On phones it docks to the bottom; from md it is a centred dialog (or a right drawer).
 */
export function Sheet({
  open,
  onClose,
  title,
  children,
  variant = "auto",
  maxWidth = 480,
  hideTitle = false,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
  variant?: "auto" | "drawer";
  maxWidth?: number;
  hideTitle?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const previous = document.activeElement as HTMLElement | null;
    ref.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "Tab" && ref.current) {
        const f = ref.current.querySelectorAll<HTMLElement>('button, [href], input, textarea, select, [tabindex]:not([tabindex="-1"])');
        if (!f.length) return;
        const first = f[0]!;
        const last = f[f.length - 1]!;
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    document.addEventListener("keydown", onKey);
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = overflow;
      previous?.focus();
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-[var(--bk-z-modal)] flex items-end justify-center md:items-center" role="presentation">
      <button type="button" aria-label="Close" tabIndex={-1} className="absolute inset-0 bg-ink-strong/40 bk-fade" onClick={onClose} />
      <div
        ref={ref}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        tabIndex={-1}
        style={{ maxWidth: variant === "drawer" ? undefined : maxWidth }}
        className={cn(
          "relative w-full overflow-y-auto bg-surface shadow-3 outline-none",
          variant === "drawer"
            ? "bk-sheet max-h-[85dvh] rounded-t-[var(--bk-radius-xl)] md:bk-drawer md:fixed md:top-0 md:right-0 md:h-dvh md:max-h-none md:w-[380px] md:rounded-none"
            : "bk-sheet max-h-[90dvh] rounded-t-[var(--bk-radius-xl)] md:m-4 md:rounded-card",
        )}
      >
        <div className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-line bg-surface px-5 py-3">
          <span className="mx-auto h-1 w-10 rounded-pill bg-line md:hidden" aria-hidden="true" />
          <h2 className={cn("absolute left-5 text-h4 font-bold text-ink md:static", hideTitle && "sr-only")}>{title}</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="absolute right-2 grid size-11 place-items-center rounded-pill text-text-muted hover:bg-surface-2 md:static"
          >
            <Icon name="x" />
          </button>
        </div>
        <div className="p-5 pb-[max(1.25rem,env(safe-area-inset-bottom))]">{children}</div>
      </div>
    </div>
  );
}

/** Polite toast that auto-dismisses after 4s. */
export function useToast() {
  const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => {
    if (!msg) return;
    const t = setTimeout(() => setMsg(null), 4000);
    return () => clearTimeout(t);
  }, [msg]);
  const node = (
    <div aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-24 z-[var(--bk-z-toast)] flex justify-center px-4 md:bottom-8">
      {msg && (
        <p className="bk-rise pointer-events-auto flex items-center gap-2 rounded-card bg-ink-strong px-4 py-3 text-small font-semibold text-[#fff] shadow-3">
          <Icon name="check" size={18} /> {msg}
        </p>
      )}
    </div>
  );
  return { show: setMsg, node };
}

export function Switch({
  checked,
  onChange,
  label,
  description,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  label: string;
  description?: string;
}) {
  return (
    <label className="flex cursor-pointer items-start justify-between gap-4 py-3">
      <span>
        <span className="block font-semibold text-text">{label}</span>
        {description && <span className="block text-small text-text-muted">{description}</span>}
      </span>
      <span className="relative mt-0.5 inline-flex shrink-0">
        <input type="checkbox" role="switch" className="peer sr-only" checked={checked} onChange={(e) => onChange(e.target.checked)} />
        <span className="h-7 w-12 rounded-pill bg-line-strong transition peer-checked:bg-ink peer-focus-visible:outline-3 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-marigold" />
        <span className="absolute top-1 left-1 size-5 rounded-pill bg-surface shadow-1 transition peer-checked:translate-x-5" />
      </span>
    </label>
  );
}

export function Chip({
  selected,
  onClick,
  children,
  className,
}: {
  selected?: boolean;
  onClick?: () => void;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onClick}
      className={cn(
        "inline-flex min-h-10 items-center gap-1.5 rounded-pill border px-4 text-small font-semibold transition",
        selected ? "border-ink bg-ink-soft text-ink" : "border-line-strong bg-surface text-text hover:bg-surface-2",
        className,
      )}
    >
      {selected && <Icon name="check" size={16} />}
      {children}
    </button>
  );
}
