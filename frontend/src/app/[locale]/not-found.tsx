import { useTranslations } from "next-intl";

import { Link } from "@/i18n/navigation";

export default function NotFound() {
  const t = useTranslations("NotFound");
  return (
    <main id="main" className="mx-auto max-w-[var(--bk-container-max)] px-4 py-24">
      <h1 className="text-h2 font-bold text-ink">{t("title")}</h1>
      <Link href="/" className="mt-6 inline-block font-semibold text-ink underline underline-offset-4">
        {t("back")}
      </Link>
    </main>
  );
}
