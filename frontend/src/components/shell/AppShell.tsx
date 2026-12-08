"use client";

import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";

import { JourneyRing } from "@/components/brand/JourneyRing";
import { Avatar } from "@/components/ui/Avatar";
import { Icon, type IconName } from "@/components/ui/Icon";
import { PinSheet } from "@/components/ui/PinPad";
import { Link, usePathname, useRouter } from "@/i18n/navigation";
import { LIVE } from "@/lib/api/auth";
import { cn } from "@/lib/cn";
import { BAND_LABEL } from "@/lib/demo/data";
import { useDemo } from "@/lib/demo/store";
import { useShellProfile, useSignOut, type ShellProfile } from "@/lib/learner/useAccountSession";
import { skinFor } from "@/lib/skins";

const NAV: { href: string; key: "home" | "learn" | "skills" | "rewards"; icon: IconName }[] = [
  { href: "/app", key: "home", icon: "home" },
  { href: "/app/learn", key: "learn", icon: "compass" },
  { href: "/app/skills", key: "skills", icon: "layers" },
  { href: "/app/rewards", key: "rewards", icon: "award" },
];

/** Applies the active profile's skin to a subtree (DESIGN_SYSTEM §7). */
export function SkinRoot({ band, children, className }: { band: Parameters<typeof skinFor>[0]; children: React.ReactNode; className?: string }) {
  return (
    <div data-skin={skinFor(band)} className={cn("min-h-dvh bg-paper text-text", className)}>
      {children}
    </div>
  );
}

/**
 * Learner AppShell (UX §2): bottom nav on phones, 88px nav rail from md,
 * top bar with Learn anything + allowance on desktop.
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  const t = useTranslations("Nav");
  const pathname = usePathname();
  const demo = useDemo();
  const profile = useShellProfile(pathname);
  const isActive = (href: string) => (href === "/app" ? pathname === "/app" : pathname.startsWith(href));
  // The API reports questions used only inside a lesson, so live mode shows no count here.
  const showAllowance = !LIVE && (profile.band === "13-17" || profile.band === "18+");

  return (
    <SkinRoot band={profile.band}>
      <div className="md:pl-[var(--bk-nav-rail-width)]">
        {/* Nav rail (md+) */}
        <nav aria-label={t("main")} className="fixed inset-y-0 left-0 z-[var(--bk-z-sticky)] hidden w-[var(--bk-nav-rail-width)] flex-col items-center gap-1 border-r border-line bg-surface py-4 md:flex">
          <Link href="/app" aria-label="BALKADU home" className="mb-4">
            <JourneyRing size={36} stroke={13} />
          </Link>
          {NAV.map((n) => (
            <Link
              key={n.href}
              href={n.href}
              aria-current={isActive(n.href) ? "page" : undefined}
              className="group flex w-[72px] flex-col items-center gap-1 rounded-card py-2 text-caption font-semibold text-text-muted aria-[current]:text-ink"
            >
              <span className="relative grid h-8 w-14 place-items-center rounded-pill transition group-hover:bg-surface-2 group-aria-[current]:bg-ink-soft">
                <Icon name={n.icon} />
                {n.key === "rewards" && <span className="absolute top-0.5 right-3 size-2 rounded-pill bg-marigold" aria-label="New badge" />}
              </span>
              {t(n.key)}
            </Link>
          ))}
        </nav>

        {/* Top bar */}
        <header className="sticky top-0 z-[var(--bk-z-sticky)] border-b border-line bg-paper/95 backdrop-blur">
          <div className="mx-auto flex h-14 max-w-[var(--bk-container-max)] items-center gap-3 px-4 md:h-16 md:px-6 lg:px-8">
            <Link href="/app" aria-label="BALKADU home" className="md:hidden">
              <JourneyRing size={30} stroke={13} />
            </Link>
            <span className="font-display text-h4 font-bold text-ink md:hidden">{t(NAV.find((n) => isActive(n.href))?.key ?? "home")}</span>
            {profile.band !== "5-8" && (
              <Link
                href="/app/learn"
                className="hidden h-11 max-w-md flex-1 items-center gap-2 rounded-pill border border-line bg-surface px-4 text-text-muted hover:border-line-strong lg:flex"
              >
                <Icon name="search" size={20} /> Learn anything
              </Link>
            )}
            <div className="ml-auto flex items-center gap-2">
              {showAllowance && (
                <span className="hidden items-center gap-2 rounded-pill bg-surface-2 px-3 py-1.5 text-small font-semibold text-text sm:inline-flex" title="Resets at midnight">
                  <span className="flex gap-0.5" aria-hidden="true">
                    {Array.from({ length: 5 }, (_, i) => (
                      <span key={i} className={cn("size-1.5 rounded-pill", i < demo.questionsLeft ? "bg-ink" : "bg-line-strong")} />
                    ))}
                  </span>
                  {demo.questionsLeft} questions left
                </span>
              )}
              <ProfileMenu profile={profile} />
            </div>
          </div>
        </header>

        <main id="main" className="mx-auto max-w-[var(--bk-container-max)] px-4 pt-5 pb-28 md:px-6 md:pb-12 lg:px-8 lg:pt-8">
          {children}
        </main>

        {/* Bottom nav (xs–sm) */}
        <nav aria-label={t("main")} className="fixed inset-x-0 bottom-0 z-[var(--bk-z-sticky)] border-t border-line bg-surface pb-[env(safe-area-inset-bottom)] md:hidden">
          <ul className="grid h-16 grid-cols-4">
            {NAV.map((n) => (
              <li key={n.href}>
                <Link
                  href={n.href}
                  aria-current={isActive(n.href) ? "page" : undefined}
                  className="group flex h-full flex-col items-center justify-center gap-0.5 text-caption font-semibold text-text-muted aria-[current]:text-ink"
                >
                  <span className="relative grid h-7 w-12 place-items-center rounded-pill group-aria-[current]:bg-ink-soft">
                    <Icon name={n.icon} size={22} />
                    {n.key === "rewards" && <span className="absolute top-0 right-2.5 size-2 rounded-pill bg-marigold" />}
                  </span>
                  {t(n.key)}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </div>
      <span className="sr-only">{BAND_LABEL[profile.band]}</span>
    </SkinRoot>
  );
}

function ProfileMenu({ profile }: { profile: ShellProfile }) {
  const t = useTranslations("Nav");
  const demo = useDemo();
  const router = useRouter();
  const { signOut, error } = useSignOut();
  const [open, setOpen] = useState(false);
  const [pin, setPin] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  // Child mode is demo-only so far; a demo child left in storage must not hide Sign out in live mode.
  const isChild = !LIVE && demo.profile.role === "child";

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => {
      if (!ref.current?.contains(e.target as Node)) setOpen(false);
    };
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);

  const go = (href: string) => {
    setOpen(false);
    if (isChild && href !== "/app/settings") setPin(true);
    else router.push(href);
  };

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Profile: ${profile.name}`}
        onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-1 rounded-pill p-0.5 hover:bg-surface-2"
      >
        <Avatar profile={profile} size={38} />
        <Icon name="chevronDown" size={16} className="hidden text-text-muted sm:block" />
      </button>
      {open && (
        <div role="menu" className="bk-fade absolute right-0 mt-2 w-64 overflow-hidden rounded-card border border-line bg-surface shadow-3">
          <div className="flex items-center gap-3 border-b border-line p-4">
            <Avatar profile={profile} size={40} />
            <div>
              <p className="font-bold text-ink">{profile.name}</p>
              <p className="text-caption text-text-muted">{profile.id && BAND_LABEL[profile.band]}</p>
            </div>
          </div>
          <ul className="py-1">
            {!isChild && (
              <MenuItem icon="users" onClick={() => go("/parent")}>
                {t("parentDashboard")}
              </MenuItem>
            )}
            <MenuItem icon="refresh" onClick={() => go("/profiles")}>
              {t("switchProfile")} {isChild && <Icon name="lock" size={14} className="ml-auto text-text-faint" />}
            </MenuItem>
            <MenuItem icon="sliders" onClick={() => go("/app/settings")}>
              {t("settings")}
            </MenuItem>
            {!isChild && (
              <MenuItem icon="logOut" onClick={signOut}>
                {t("signOut")}
              </MenuItem>
            )}
          </ul>
          {error && (
            <p role="alert" className="border-t border-line p-4 text-small font-semibold text-retry">
              {error}
            </p>
          )}
        </div>
      )}
      <PinSheet
        open={pin}
        onClose={() => setPin(false)}
        onSuccess={() => {
          setPin(false);
          demo.set({ activeId: "priya" });
          router.push("/profiles");
        }}
      />
    </div>
  );
}

function MenuItem({ icon, onClick, children }: { icon: IconName; onClick: () => void; children: React.ReactNode }) {
  return (
    <li>
      <button type="button" role="menuitem" onClick={onClick} className="flex min-h-11 w-full items-center gap-3 px-4 text-left text-small font-semibold text-text hover:bg-surface-2">
        <Icon name={icon} size={20} className="text-text-muted" />
        {children}
      </button>
    </li>
  );
}
