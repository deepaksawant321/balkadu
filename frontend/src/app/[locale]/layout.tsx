import type { Metadata, Viewport } from "next";
import { notFound } from "next/navigation";
import { hasLocale, NextIntlClientProvider } from "next-intl";
import { getTranslations, setRequestLocale } from "next-intl/server";

import { routing } from "@/i18n/routing";
import { OfflineBanner } from "@/components/pwa/OfflineBanner";
import { PendingAnswers } from "@/components/pwa/PendingAnswers";
import { PwaRegister } from "@/components/pwa/PwaRegister";
import { DemoProvider } from "@/lib/demo/store";
import { skinFor } from "@/lib/skins";

import { fontVariables } from "../fonts";
import "../globals.css";

export function generateStaticParams() {
  return routing.locales.map((locale) => ({ locale }));
}

export async function generateMetadata({ params }: LayoutProps<"/[locale]">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Meta" });
  return { title: t("title"), description: t("description"), icons: { icon: "/icons/icon.svg", apple: "/icons/icon-192.png" } };
}

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#1F2A6B",
};

export default async function LocaleLayout({ children, params }: LayoutProps<"/[locale]">) {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) notFound();
  setRequestLocale(locale);
  const t = await getTranslations({ locale, namespace: "Common" });

  return (
    // Guests get the Studio skin; signed-in profiles will set it from their band (F2/F4).
    <html lang={locale} data-skin={skinFor(null)} className={fontVariables}>
      <body>
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-sm focus:bg-surface focus:px-4 focus:py-2"
        >
          {t("skipToContent")}
        </a>
        <NextIntlClientProvider>
          <PwaRegister />
          <OfflineBanner />
          <PendingAnswers />
          <DemoProvider>{children}</DemoProvider>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
