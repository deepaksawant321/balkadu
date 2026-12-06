import { Logo } from "@/components/brand/JourneyRing";
import { Icon } from "@/components/ui/Icon";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/cn";

/** Centred card, max 440px on every breakpoint, with progress dots (S-PUB-02). */
export function StepCard({
  step,
  total,
  onBack,
  children,
  wide = false,
}: {
  step?: number;
  total?: number;
  onBack?: () => void;
  children: React.ReactNode;
  wide?: boolean;
}) {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="flex h-16 items-center justify-between px-4 md:px-6">
        <Link href="/" aria-label="BALKADU home">
          <Logo />
        </Link>
        {total ? (
          <span className="flex gap-1.5" role="img" aria-label={`Step ${step} of ${total}`}>
            {Array.from({ length: total }, (_, i) => (
              <span key={i} className={cn("h-2 rounded-pill transition-all", i + 1 === step ? "w-6 bg-ink" : i + 1 < (step ?? 0) ? "w-2 bg-ink" : "w-2 bg-line-strong")} />
            ))}
          </span>
        ) : null}
      </header>
      <main id="main" className="flex flex-1 items-start justify-center px-4 pt-4 pb-12 md:items-center md:pt-0">
        <div className={cn("bk-rise w-full rounded-card border border-line bg-surface p-5 shadow-2 sm:p-8", wide ? "max-w-[560px]" : "max-w-[440px]")}>
          {onBack && (
            <button type="button" onClick={onBack} className="-mt-2 -ml-2 mb-2 inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-small font-semibold text-text-muted hover:text-ink">
              <Icon name="arrowLeft" size={18} /> Back
            </button>
          )}
          {children}
        </div>
      </main>
    </div>
  );
}

/** Six single-digit boxes with paste support and one-time-code autofill. */
export function OtpInput({ value, onChange, error }: { value: string; onChange: (v: string) => void; error?: boolean }) {
  const digits = value.padEnd(6, " ").slice(0, 6).split("");
  return (
    <div className="flex justify-between gap-2" role="group" aria-label="6-digit code">
      {digits.map((d, i) => (
        <input
          key={i}
          id={`otp-${i}`}
          inputMode="numeric"
          autoComplete={i === 0 ? "one-time-code" : "off"}
          maxLength={6}
          aria-label={`Digit ${i + 1}`}
          value={d.trim()}
          onChange={(e) => {
            const raw = e.target.value.replace(/\D/g, "");
            if (raw.length > 1) {
              onChange(raw.slice(0, 6));
              document.getElementById(`otp-${Math.min(5, raw.length - 1)}`)?.focus();
              return;
            }
            const next = value.padEnd(6, " ").split("");
            next[i] = raw || " ";
            onChange(next.join("").trimEnd());
            if (raw && i < 5) document.getElementById(`otp-${i + 1}`)?.focus();
          }}
          onKeyDown={(e) => {
            if (e.key === "Backspace" && !d.trim() && i > 0) document.getElementById(`otp-${i - 1}`)?.focus();
          }}
          className={cn(
            "h-14 w-full min-w-0 rounded-card border-2 bg-surface-2 text-center text-h3 font-bold text-text outline-none focus:border-ink",
            error ? "border-retry" : "border-line",
          )}
        />
      ))}
    </div>
  );
}
