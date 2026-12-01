"use client";

import { useState } from "react";

import { Logo } from "@/components/brand/JourneyRing";
import { Avatar } from "@/components/ui/Avatar";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Overlay";
import { Link, useRouter } from "@/i18n/navigation";
import { btn, card, cn } from "@/lib/cn";
import { BAND_LABEL, PROFILES, type Profile } from "@/lib/demo/data";
import { useDemo } from "@/lib/demo/store";

// Profile switcher (UX §3.3): own profile, children, parent dashboard, add a child.
export default function ProfilesPage() {
  const router = useRouter();
  const demo = useDemo();
  const [handTo, setHandTo] = useState<Profile | null>(null);

  const open = (p: Profile) => {
    if (p.role === "child") setHandTo(p);
    else {
      demo.signIn(p.id);
      router.push("/app");
    }
  };

  const start = (p: Profile) => {
    demo.signIn(p.id);
    router.push(p.band === "5-8" ? `/kids/${p.id}` : "/app");
  };

  return (
    <div className="min-h-dvh">
      <header className="flex h-16 items-center justify-between px-4 md:px-6">
        <Logo />
        <button type="button" onClick={() => { demo.signOut(); router.push("/"); }} className={btn("ghost", "sm")}>
          <Icon name="logOut" size={18} /> Sign out
        </button>
      </header>
      <main id="main" className="mx-auto max-w-3xl px-4 py-8 md:py-16">
        <h1 className="text-center text-h2 font-bold text-ink md:text-h1">Who&apos;s learning now?</h1>
        <ul className="mt-10 grid grid-cols-2 gap-4 md:grid-cols-4">
          {PROFILES.map((p) => (
            <li key={p.id}>
              <button
                type="button"
                onClick={() => open(p)}
                className={cn(card, "flex w-full flex-col items-center gap-3 p-5 transition hover:-translate-y-0.5 hover:shadow-2")}
              >
                <Avatar profile={p} size={72} />
                <span className="text-h4 font-bold text-ink">{p.role === "adult" ? `${p.name} (me)` : p.name}</span>
                <span className="text-caption text-text-muted">{BAND_LABEL[p.band]}</span>
              </button>
            </li>
          ))}
        </ul>
        <div className="mt-8 grid gap-3 sm:grid-cols-2">
          <Link href="/parent" className={cn(card, "flex min-h-16 items-center gap-3 p-4 hover:bg-surface-2")}>
            <span className="grid size-11 place-items-center rounded-card bg-ink-soft text-ink">
              <Icon name="users" />
            </span>
            <span>
              <span className="block font-bold text-ink">Parent dashboard</span>
              <span className="block text-small text-text-muted">Progress, reports and controls</span>
            </span>
          </Link>
          <Link href="/parent/add-child" className={cn(card, "flex min-h-16 items-center gap-3 p-4 hover:bg-surface-2")}>
            <span className="grid size-11 place-items-center rounded-card bg-marigold-soft text-marigold-text">
              <Icon name="plus" />
            </span>
            <span>
              <span className="block font-bold text-ink">Add a child</span>
              <span className="block text-small text-text-muted">Consent, profile and controls</span>
            </span>
          </Link>
        </div>
      </main>

      <Sheet open={!!handTo} onClose={() => setHandTo(null)} title={`Hand the device to ${handTo?.name}?`} maxWidth={420}>
        {handTo && (
          <div className="text-center">
            <Avatar profile={handTo} size={80} className="mx-auto" />
            <p className="mt-4 text-text">
              {handTo.name}&apos;s {handTo.band === "5-8" ? "child mode" : "learning space"} will start. Leaving it needs your parent PIN.
            </p>
            <button type="button" onClick={() => start(handTo)} className={btn("primary", "md", "mt-6 w-full")}>
              Start {handTo.name}&apos;s session
            </button>
            <button type="button" onClick={() => setHandTo(null)} className={btn("ghost", "md", "mt-2 w-full")}>
              Cancel
            </button>
          </div>
        )}
      </Sheet>
    </div>
  );
}
