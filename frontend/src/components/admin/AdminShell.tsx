"use client";

import { useEffect, useState } from "react";

import { Logo } from "@/components/brand/JourneyRing";
import { SkinRoot } from "@/components/shell/AppShell";
import { Link, usePathname } from "@/i18n/navigation";
import { isStaff } from "@/lib/api/admin";
import { LIVE, problemMessage } from "@/lib/api/auth";
import { getMe } from "@/lib/api/learner";
import { card, cn } from "@/lib/cn";

const NAV = [
  { href: "/admin/review", label: "Review queue" },
  { href: "/admin/cases", label: "Safety cases" },
  { href: "/admin/content", label: "Content" },
  { href: "/admin/analytics", label: "Analytics" },
];

type Gate = "checking" | "ok" | "demo" | "not_staff" | { error: string };

/** Staff area: the shell, and a gate so only a signed-in staff account sees the screens (the server checks again). */
export function AdminShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [gate, setGate] = useState<Gate>(LIVE ? "checking" : "demo");

  useEffect(() => {
    if (!LIVE) return;
    let alive = true;
    getMe().then((me) => {
      if (!alive) return;
      if (!me.ok) setGate({ error: problemMessage(me.problem) });
      else setGate(isStaff(me.data) ? "ok" : "not_staff");
    });
    return () => {
      alive = false;
    };
  }, []);

  return (
    <SkinRoot band="18+">
      <header className="sticky top-0 z-[var(--bk-z-sticky)] border-b border-line bg-surface/95 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-[var(--bk-container-max)] items-center gap-4 px-4 md:h-16 md:px-6">
          <Logo />
          <span className="rounded-pill bg-ink-soft px-2 py-0.5 text-caption font-bold text-ink">Staff</span>
          <nav aria-label="Staff" className="ml-2">
            <ul className="flex gap-1">
              {NAV.map((n) => (
                <li key={n.href}>
                  <Link href={n.href} aria-current={pathname.startsWith(n.href) ? "page" : undefined} className="flex min-h-11 items-center rounded-pill px-4 font-semibold text-text-muted hover:bg-surface-2 aria-[current]:bg-ink-soft aria-[current]:text-ink">
                    {n.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-[var(--bk-container-max)] px-4 py-6 md:px-6">
        {gate === "ok" ? (
          children
        ) : (
          <div className={cn(card, "mx-auto max-w-lg p-6 text-center")} role={typeof gate === "object" ? "alert" : "status"}>
            {gate === "checking" && <p className="text-text-muted">Checking your access…</p>}
            {gate === "demo" && <p className="text-text">The staff screens need the live service. They are switched off in the demo.</p>}
            {gate === "not_staff" && <p className="text-text">This area is for BALKADU staff.</p>}
            {typeof gate === "object" && <p className="text-text">{gate.error}</p>}
          </div>
        )}
      </main>
    </SkinRoot>
  );
}
