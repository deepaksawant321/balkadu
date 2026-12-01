"use client";

import { useState } from "react";

import { cn } from "@/lib/cn";

import { Icon } from "./Icon";
import { Sheet } from "./Overlay";

export const DEMO_PIN = "1234";

/** Parent PIN for leaving child mode (UX §3.3). Demo PIN: 1234. */
export function PinSheet({ open, onClose, onSuccess }: { open: boolean; onClose: () => void; onSuccess: () => void }) {
  const [pin, setPin] = useState("");
  const [error, setError] = useState(false);

  const press = (d: string) => {
    if (pin.length >= 4) return;
    const next = pin + d;
    setPin(next);
    setError(false);
    if (next.length === 4) {
      setTimeout(() => {
        if (next === DEMO_PIN) {
          setPin("");
          onSuccess();
        } else {
          setError(true);
          setPin("");
        }
      }, 150);
    }
  };

  return (
    <Sheet open={open} onClose={() => { setPin(""); onClose(); }} title="Parent PIN" maxWidth={380}>
      <p className="text-center text-text-muted">Grown-ups only. Enter your PIN to leave child mode.</p>
      <div className={cn("my-5 flex justify-center gap-3", error && "bk-shake")} aria-live="polite">
        {[0, 1, 2, 3].map((i) => (
          <span key={i} className={cn("size-4 rounded-pill border-2", i < pin.length ? "border-ink bg-ink" : "border-line-strong")} />
        ))}
        <span className="sr-only">{pin.length} of 4 digits entered</span>
      </div>
      {error && <p className="-mt-2 mb-3 text-center text-small font-semibold text-retry">That PIN didn&apos;t match. Try again.</p>}
      <div className="mx-auto grid max-w-64 grid-cols-3 gap-3">
        {["1", "2", "3", "4", "5", "6", "7", "8", "9", "", "0"].map((d, i) =>
          d ? (
            <button key={i} type="button" onClick={() => press(d)} className="h-14 rounded-card bg-surface-2 text-h3 font-bold text-ink hover:bg-ink-soft">
              {d}
            </button>
          ) : (
            <span key={i} />
          ),
        )}
        <button type="button" aria-label="Delete" onClick={() => setPin((p) => p.slice(0, -1))} className="grid h-14 place-items-center rounded-card text-text-muted hover:bg-surface-2">
          <Icon name="arrowLeft" />
        </button>
      </div>
      <p className="mt-4 text-center text-caption text-text-faint">Demo PIN: 1234</p>
    </Sheet>
  );
}
