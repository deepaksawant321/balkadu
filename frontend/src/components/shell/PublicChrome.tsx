"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";

import { JourneyRing, Logo } from "@/components/brand/JourneyRing";
import { LanguageSwitcher } from "@/components/LanguageSwitcher";
import { Icon } from "@/components/ui/Icon";
import { Link } from "@/i18n/navigation";
import { btn } from "@/lib/cn";

/** TopBarPublic (S-PUB-01): marketing links collapse into a menu below 1024px. */
export function PublicTopBar() {
  const t = useTranslations();
  const [open, setOpen] = useState(false);
  const links = [
    ["#how", t("Nav.how")],
    ["#families", t("Nav.families")],
    ["#schools", t("Nav.schools")],
    ["#safety", t("Nav.safety")],
  ] as const;

  return (
    <header className="sticky top-0 z-[var(--bk-z-sticky)] border-b border-line bg-paper/95 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-[var(--bk-container-max)] items-center justify-between gap-3 px-4 md:px-6 lg:h-[72px] lg:px-8">
        <Link href="/" aria-label="BALKADU home" className="shrink-0 rounded-sm">
          <Logo responsive />
        </Link>
        <nav aria-label={t("Nav.main")} className="hidden lg:block">
          <ul className="flex items-center gap-7">
            {links.map(([href, label]) => (
              <li key={href}>
                <a href={href} className="font-medium text-text hover:text-ink">
                  {label}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <div className="flex items-center gap-1 sm:gap-2">
          <div className="hidden md:block">
            <LanguageSwitcher />
          </div>
          <Link href="/signin" className={btn("ghost", "md", "hidden sm:inline-flex")}>
            {t("Common.signIn")}
          </Link>
          <Link href="/start" className={btn("primary", "md", "px-3 text-small whitespace-nowrap sm:px-4 sm:text-body")}>
            {t("Common.startLearning")}
          </Link>
          <button
            type="button"
            className="grid size-11 place-items-center rounded-card text-ink hover:bg-surface-2 lg:hidden"
            aria-expanded={open}
            aria-controls="public-menu"
            aria-label={open ? t("Nav.close") : t("Nav.menu")}
            onClick={() => setOpen((o) => !o)}
          >
            <Icon name={open ? "x" : "menu"} />
          </button>
        </div>
      </div>
      {open && (
        <div id="public-menu" className="bk-fade border-t border-line bg-surface px-4 pb-5 lg:hidden">
          <ul className="flex flex-col py-2">
            {links.map(([href, label]) => (
              <li key={href}>
                <a href={href} onClick={() => setOpen(false)} className="flex min-h-12 items-center border-b border-line font-semibold text-text">
                  {label}
                </a>
              </li>
            ))}
            <li className="sm:hidden">
              <Link href="/signin" className="flex min-h-12 items-center border-b border-line font-semibold text-ink">
                {t("Common.signIn")}
              </Link>
            </li>
          </ul>
          <div className="pt-3 md:hidden">
            <LanguageSwitcher />
          </div>
        </div>
      )}
    </header>
  );
}

export function PublicFooter() {
  const t = useTranslations();
  return (
    <footer className="border-t border-line bg-surface">
      <div className="mx-auto grid max-w-[var(--bk-container-max)] gap-8 px-4 py-12 md:grid-cols-[2fr_1fr_1fr] md:px-6 lg:px-8">
        <div>
          <Logo />
          <p className="mt-3 max-w-xs text-small text-text-muted">{t("Landing.footerTag")}</p>
          <div className="mt-4">
            <LanguageSwitcher />
          </div>
        </div>
        <ul className="space-y-2 text-small">
          <li><a href="#how" className="text-text-muted hover:text-ink">{t("Nav.how")}</a></li>
          <li><a href="#families" className="text-text-muted hover:text-ink">{t("Nav.families")}</a></li>
          <li><a href="#schools" className="text-text-muted hover:text-ink">{t("Nav.schools")}</a></li>
        </ul>
        <ul className="space-y-2 text-small">
          <li><a href="#safety" className="text-text-muted hover:text-ink">{t("Landing.privacy")}</a></li>
          <li><a href="#safety" className="text-text-muted hover:text-ink">{t("Landing.terms")}</a></li>
          <li><a href="mailto:hello@balkadu.in" className="text-text-muted hover:text-ink">{t("Landing.contact")}</a></li>
        </ul>
      </div>
      <div className="border-t border-line py-4 text-center text-caption text-text-faint">{t("Landing.rights")}</div>
    </footer>
  );
}

/** Small decorative ring used as an accent. */
export function RingAccent({ size = 64 }: { size?: number }) {
  return <JourneyRing size={size} stroke={12} />;
}
