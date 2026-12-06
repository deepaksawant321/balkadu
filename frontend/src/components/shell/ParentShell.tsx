"use client";

import { useTranslations } from "next-intl";

import { Logo } from "@/components/brand/JourneyRing";
import { Icon, type IconName } from "@/components/ui/Icon";
import { Link, usePathname } from "@/i18n/navigation";
import { btn, cn } from "@/lib/cn";
import { useDemo } from "@/lib/demo/store";

import { SkinRoot } from "./AppShell";

const NAV: { href: string; key: "family" | "reports" | "controls"; icon: IconName }[] = [
  { href: "/parent", key: "family", icon: "users" },
  { href: "/parent/reports", key: "reports", icon: "chart" },
  { href: "/parent/controls", key: "controls", icon: "sliders" },
];

/** Parent shell (UX §3.1): Family · Reports · Controls, plus "My learning". Studio skin, no gamification. */
export function ParentShell({ children }: { children: React.ReactNode }) {
  const t = useTranslations("Nav");
  const pathname = usePathname();
  const demo = useDemo();
  const active = (href: string) => (href === "/parent" ? pathname === "/parent" || pathname.startsWith("/parent/child") : pathname.startsWith(href));

  return (
    <SkinRoot band="18+">
      <header className="sticky top-0 z-[var(--bk-z-sticky)] border-b border-line bg-surface/95 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-[var(--bk-container-max)] items-center gap-4 px-4 md:h-16 md:px-6 lg:px-8">
          <Link href="/parent" aria-label="balkadu, parent dashboard">
            <Logo />
          </Link>
          <nav aria-label={t("main")} className="ml-4 hidden md:block">
            <ul className="flex gap-1">
              {NAV.map((n) => (
                <li key={n.href}>
                  <Link href={n.href} aria-current={active(n.href) ? "page" : undefined} className="flex min-h-11 items-center gap-2 rounded-pill px-4 font-semibold text-text-muted hover:bg-surface-2 aria-[current]:bg-ink-soft aria-[current]:text-ink">
                    <Icon name={n.icon} size={20} /> {t(n.key)}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
          <Link href="/profiles" aria-label={t("switchProfile")} className={btn("secondary", "sm", "ml-auto")}>
            <Icon name="refresh" size={16} /> <span className="hidden sm:inline">{t("switchProfile")}</span>
          </Link>
          <Link href="/app" onClick={() => demo.set({ activeId: "priya" })} className={btn("primary", "sm")}>
            {t("myLearning")}
          </Link>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-[var(--bk-container-max)] px-4 pt-5 pb-28 md:px-6 md:pb-12 lg:px-8 lg:pt-8">
        {children}
      </main>
      <nav aria-label={t("main")} className="fixed inset-x-0 bottom-0 z-[var(--bk-z-sticky)] border-t border-line bg-surface pb-[env(safe-area-inset-bottom)] md:hidden">
        <ul className="grid h-16 grid-cols-3">
          {NAV.map((n) => (
            <li key={n.href}>
              <Link href={n.href} aria-current={active(n.href) ? "page" : undefined} className={cn("group flex h-full flex-col items-center justify-center gap-0.5 text-caption font-semibold text-text-muted aria-[current]:text-ink")}>
                <span className="grid h-7 w-12 place-items-center rounded-pill group-aria-[current]:bg-ink-soft">
                  <Icon name={n.icon} size={22} />
                </span>
                {t(n.key)}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </SkinRoot>
  );
}

export function TimeBars({ minutes, height = 56, labels = true }: { minutes: number[]; height?: number; labels?: boolean }) {
  const max = Math.max(...minutes, 30);
  return (
    <figure>
      <div className="flex items-end gap-1.5" style={{ height }} aria-hidden="true">
        {minutes.map((m, i) => (
          <div key={i} className="flex flex-1 flex-col items-center justify-end gap-1" style={{ height }}>
            <div className={cn("w-full rounded-t-[4px]", m ? "bg-ink" : "bg-line")} style={{ height: `${Math.max(6, (m / max) * (height - (labels ? 18 : 0)))}px` }} />
            {labels && <span className="text-caption leading-none text-text-faint">{"MTWTFSS"[i]}</span>}
          </div>
        ))}
      </div>
      <div className="sr-only">
      <table>
        <caption>Minutes of learning per day, Monday to Sunday</caption>
        <tbody>
          <tr>
            {minutes.map((m, i) => (
              <td key={i}>
                {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][i]}: {m} min
              </td>
            ))}
          </tr>
        </tbody>
      </table>
      </div>
    </figure>
  );
}
