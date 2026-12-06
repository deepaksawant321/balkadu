import { useTranslations } from "next-intl";
import { setRequestLocale } from "next-intl/server";
import { use } from "react";

import { JourneyRing, STEP_KEYS, STEP_LABELS } from "@/components/brand/JourneyRing";
import { PublicFooter, PublicTopBar } from "@/components/shell/PublicChrome";
import { Icon, type IconName } from "@/components/ui/Icon";
import { Link } from "@/i18n/navigation";
import { btn, card, cn } from "@/lib/cn";

// S-PUB-01 · Landing page. Copy rule: no invented statistics or testimonials.
export default function Landing({ params }: PageProps<"/[locale]">) {
  const { locale } = use(params);
  setRequestLocale(locale);
  const t = useTranslations("Landing");
  const c = useTranslations("Common");

  const ages = [
    { n: 1, skin: "sprout", radius: "rounded-[28px]", font: "font-playful", tone: "bg-marigold-soft" },
    { n: 2, skin: "explorer", radius: "rounded-[20px]", font: "font-playful", tone: "bg-success-soft" },
    { n: 3, skin: "focus", radius: "rounded-[14px]", font: "font-display", tone: "bg-info-soft" },
    { n: 4, skin: "studio", radius: "rounded-[14px]", font: "font-display", tone: "bg-ink-soft" },
  ] as const;

  return (
    <>
      <PublicTopBar />
      <main id="main">
        {/* Hero */}
        <section className="px-4 pt-10 pb-16 md:px-6 lg:px-8 lg:pt-20 lg:pb-24">
          <div className="mx-auto grid max-w-[var(--bk-container-max)] items-center gap-10 md:grid-cols-2 lg:grid-cols-[7fr_5fr] lg:gap-12">
            <div className="flex flex-col gap-6">
              <span className="self-start rounded-pill bg-marigold-soft px-3.5 py-1.5 text-small font-semibold text-marigold-text">
                {t("badge")}
              </span>
              <h1 className="text-[clamp(2.5rem,7vw,4.25rem)] leading-[1.02] font-extrabold tracking-[-0.015em] text-ink">
                {t("title")}
              </h1>
              <p className="max-w-[56ch] text-body-lg text-text-muted md:text-[1.25rem]">{t("subtitle")}</p>
              <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap">
                <Link href="/start" className={btn("accent", "lg")}>
                  {c("startLearning")} <Icon name="arrowRight" size={20} />
                </Link>
                <Link href="/start?for=family" className={btn("secondary", "lg")}>
                  {c("setUpFamily")}
                </Link>
              </div>
              <p className="flex items-center gap-2 text-small text-text-muted">
                <Icon name="shield" size={18} className="text-success" /> {t("heroNote")}
              </p>
            </div>

            {/* Journey preview card wrapped by the ring */}
            <div className="relative mx-auto w-full max-w-md">
              <div aria-hidden="true" className="absolute -top-10 -right-8 hidden opacity-90 sm:block">
                <JourneyRing size={180} stroke={10} current={2} />
              </div>
              <div className={cn(card, "relative p-5 shadow-3 md:p-6")}>
                <p className="text-caption font-semibold tracking-wide text-marigold-text uppercase">{t("sampleLabel")}</p>
                <h2 className="mt-1 text-h3 font-bold text-ink">{t("sampleTitle")}</h2>
                <p className="text-small text-text-muted">{t("sampleMeta")}</p>
                <ol className="mt-4 flex flex-wrap gap-1.5" aria-label={t("sampleStep")}>
                  {STEP_KEYS.map((k, i) => (
                    <li
                      key={k}
                      className={cn(
                        "rounded-pill px-2.5 py-1 text-caption font-semibold",
                        i < 1 ? "bg-ink text-surface" : i === 1 ? "bg-marigold text-ink-strong" : "bg-surface-2 text-text-muted",
                      )}
                    >
                      {STEP_LABELS[k]}
                    </li>
                  ))}
                </ol>
                <div className="mt-4 rounded-card bg-surface-2 p-4">
                  <p className="text-caption font-semibold text-text-muted">{t("sampleStep")}</p>
                  <p className="mt-1 text-body text-text">{t("sampleCard")}</p>
                </div>
                <div className="mt-4 flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-small text-success">
                    <Icon name="check" size={16} /> Made with AI · reviewed
                  </span>
                  <span className={btn("primary", "sm")}>Next</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Age strip */}
        <section id="families" className="bg-surface px-4 py-16 md:px-6 lg:px-8 lg:py-24">
          <div className="mx-auto max-w-[var(--bk-container-max)]">
            <h2 className="text-h2 font-bold text-ink lg:text-h1">{t("agesTitle")}</h2>
            <p className="mt-3 max-w-2xl text-body-lg text-text-muted">{t("agesSub")}</p>
            <ul tabIndex={0} className="bk-scroll-x -mx-4 mt-8 flex snap-x snap-mandatory gap-4 overflow-x-auto px-4 pb-2 md:mx-0 md:grid md:grid-cols-2 md:overflow-visible md:px-0 lg:grid-cols-4">
              {ages.map((a) => (
                <li
                  key={a.n}
                  className={cn("w-[80%] shrink-0 snap-start border border-line p-5 sm:w-[60%] md:w-auto", a.radius, a.tone)}
                >
                  <div className="flex items-center justify-between">
                    <span className={cn("text-h4 font-bold text-ink", a.font)}>{t(`age${a.n}`)}</span>
                    <span className="rounded-pill bg-surface px-2.5 py-0.5 text-caption font-bold text-text">{t(`age${a.n}Range`)}</span>
                  </div>
                  <div className={cn("mt-4 bg-surface p-3", a.radius)} aria-hidden="true">
                    <div className="flex items-center gap-2">
                      <JourneyRing size={a.n <= 2 ? 40 : 32} stroke={13} current={a.n + 1} />
                      <div className="flex-1 space-y-1.5">
                        <div className="h-2 w-3/4 rounded-pill bg-line" />
                        <div className="h-2 w-1/2 rounded-pill bg-line" />
                      </div>
                    </div>
                  </div>
                  <p className="mt-4 text-small text-text">{t(`age${a.n}Desc`)}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* How it works */}
        <section id="how" className="px-4 py-16 md:px-6 lg:px-8 lg:py-24">
          <div className="mx-auto max-w-[var(--bk-container-max)]">
            <h2 className="text-h2 font-bold text-ink lg:text-h1">{t("howTitle")}</h2>
            <p className="mt-3 max-w-2xl text-body-lg text-text-muted">{t("howSub")}</p>
            <ol className="mt-10 grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
              {STEP_KEYS.map((k, i) => (
                <li key={k} className={cn(card, "relative p-4")}>
                  <div className="flex items-center gap-2">
                    <span
                      className={cn(
                        "grid size-8 place-items-center rounded-pill text-small font-bold",
                        i === 0 ? "bg-marigold text-ink-strong" : "bg-ink text-surface",
                      )}
                    >
                      {i + 1}
                    </span>
                    <span className="font-display font-bold text-ink">{STEP_LABELS[k]}</span>
                  </div>
                  <p className="mt-2 text-small text-text-muted">{t(`s${i + 1}`)}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Not a chatbot */}
        <section className="bg-ink-strong px-4 py-16 text-[#fff] md:px-6 lg:px-8 lg:py-24">
          <div className="mx-auto max-w-[var(--bk-container-max)]">
            <h2 className="text-h2 font-bold lg:text-h1">{t("notChatTitle")}</h2>
            <div className="mt-8 grid gap-4 md:grid-cols-2">
              <div className="rounded-card border border-[#ffffff33] p-6">
                <p className="flex items-center gap-2 font-semibold opacity-80">
                  <Icon name="message" /> {t("chatLabel")}
                </p>
                <div className="mt-4 rounded-card bg-[#ffffff14] p-4 text-small opacity-80">“How do vaccines work?”</div>
                <p className="mt-4 text-body-lg opacity-90">{t("chatResult")}</p>
              </div>
              <div className="rounded-card bg-[#fff] p-6 text-text">
                <p className="flex items-center gap-2 font-semibold text-ink">
                  <JourneyRing size={24} stroke={14} /> {t("bkLabel")}
                </p>
                <div className="mt-4 flex flex-wrap gap-1.5">
                  {STEP_KEYS.map((k) => (
                    <span key={k} className="rounded-pill bg-ink-soft px-2.5 py-1 text-caption font-semibold text-ink">
                      {STEP_LABELS[k]}
                    </span>
                  ))}
                </div>
                <p className="mt-4 text-body-lg">{t("bkResult")}</p>
              </div>
            </div>
          </div>
        </section>

        {/* For parents */}
        <section id="safety" className="px-4 py-16 md:px-6 lg:px-8 lg:py-24">
          <div className="mx-auto grid max-w-[var(--bk-container-max)] items-start gap-10 lg:grid-cols-2">
            <div>
              <h2 className="text-h2 font-bold text-ink lg:text-h1">{t("parentsTitle")}</h2>
              <ul className="mt-8 space-y-4">
                {(["p1", "p2", "p3", "p4"] as const).map((k, i) => (
                  <li key={k} className="flex gap-3">
                    <span className="grid size-10 shrink-0 place-items-center rounded-card bg-success-soft text-success">
                      <Icon name={(["shield", "eye", "clock", "chart"] as IconName[])[i] ?? "check"} size={20} />
                    </span>
                    <span className="pt-2 text-body-lg text-text">{t(k)}</span>
                  </li>
                ))}
              </ul>
            </div>
            <div className={cn(card, "p-6 shadow-2")}>
              <div className="flex items-center justify-between">
                <h3 className="text-h3 font-bold text-ink">{t("reportTitle")}</h3>
                <span className="rounded-pill bg-surface-2 px-3 py-1 text-caption font-semibold text-text-muted">23–29 Nov</span>
              </div>
              <ul className="mt-5 space-y-4">
                <li className="flex gap-3">
                  <Icon name="check" className="mt-0.5 shrink-0 text-success" />
                  <span>{t("reportLine1")}</span>
                </li>
                <li className="flex gap-3">
                  <Icon name="bulb" className="mt-0.5 shrink-0 text-marigold-text" />
                  <span>{t("reportLine2")}</span>
                </li>
                <li className="flex gap-3">
                  <Icon name="clock" className="mt-0.5 shrink-0 text-info" />
                  <span>{t("reportLine3")}</span>
                </li>
              </ul>
              <div className="mt-6 flex h-20 items-end gap-2" aria-hidden="true">
                {[18, 25, 0, 32, 20, 15, 28].map((m, i) => (
                  <div key={i} className="flex flex-1 flex-col items-center gap-1">
                    <div className="w-full rounded-t-sm bg-ink" style={{ height: `${Math.max(4, m * 2)}px`, opacity: m ? 1 : 0.2 }} />
                    <span className="text-caption text-text-faint">{"MTWTFSS"[i]}</span>
                  </div>
                ))}
              </div>
              <Link href="/start?for=family" className={btn("primary", "md", "mt-6 w-full")}>
                {c("setUpFamily")}
              </Link>
            </div>
          </div>
        </section>

        {/* Schools */}
        <section id="schools" className="px-4 pb-16 md:px-6 lg:px-8 lg:pb-24">
          <div className="mx-auto flex max-w-[var(--bk-container-max)] flex-col gap-6 rounded-card bg-marigold-soft p-6 md:flex-row md:items-center md:p-10">
            <span className="grid size-14 shrink-0 place-items-center rounded-card bg-surface text-ink">
              <Icon name="school" size={28} />
            </span>
            <div className="flex-1">
              <h2 className="text-h3 font-bold text-ink md:text-h2">{t("schoolsTitle")}</h2>
              <p className="mt-2 max-w-2xl text-text">{t("schoolsSub")}</p>
            </div>
            <a href="mailto:schools@balkadu.in" className={btn("primary", "md")}>
              {t("schoolsCta")}
            </a>
          </div>
        </section>

        {/* Languages */}
        <section className="bg-surface px-4 py-16 md:px-6 lg:px-8 lg:py-24">
          <div className="mx-auto max-w-[var(--bk-container-max)]">
            <h2 className="text-h2 font-bold text-ink lg:text-h1">{t("langTitle")}</h2>
            <p className="mt-3 max-w-2xl text-body-lg text-text-muted">{t("langSub")}</p>
            <div className="mt-8 grid gap-4 md:grid-cols-3">
              {[
                { lang: "en", label: "English", title: "Comparing fractions", body: "1/3 of a bhakri is more than 1/4: fewer cuts make bigger pieces." },
                { lang: "hi", label: "हिंदी", title: "भिन्नों की तुलना", body: "भाकरी का 1/3 हिस्सा 1/4 से बड़ा है: कम टुकड़े यानी बड़े टुकड़े।" },
                { lang: "mr", label: "मराठी", title: "अपूर्णांकांची तुलना", body: "भाकरीचा 1/3 भाग 1/4 पेक्षा मोठा: कमी तुकडे म्हणजे मोठे तुकडे." },
              ].map((s) => (
                <div key={s.lang} lang={s.lang} className={cn(card, "p-5")}>
                  <span className="rounded-pill bg-ink-soft px-2.5 py-1 text-caption font-bold text-ink">{s.label}</span>
                  <h3 className="mt-3 text-h4 font-bold text-ink">{s.title}</h3>
                  <p className="mt-1 text-text-muted">{s.body}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Trust */}
        <section className="px-4 py-16 md:px-6 lg:px-8">
          <div className="mx-auto max-w-[var(--bk-container-max)]">
            <h2 className="text-h3 font-bold text-ink md:text-h2">{t("trustTitle")}</h2>
            <ul className="mt-6 grid gap-4 md:grid-cols-3">
              {(["t1", "t2", "t3"] as const).map((k) => (
                <li key={k} className="flex items-start gap-3 rounded-card border border-line p-4">
                  <Icon name="lock" className="mt-0.5 shrink-0 text-ink" />
                  <span>{t(k)}</span>
                </li>
              ))}
            </ul>
            <p className="mt-4 text-small text-text-muted">{t("trustNote")}</p>
          </div>
        </section>

        {/* Final CTA */}
        <section className="px-4 pb-20 md:px-6 lg:px-8">
          <div className="mx-auto flex max-w-[var(--bk-container-max)] flex-col items-center gap-6 rounded-card bg-ink p-8 text-center md:p-14">
            <JourneyRing size={72} stroke={12} />
            <h2 className="text-h2 font-bold text-surface lg:text-h1">{t("ctaTitle")}</h2>
            <div className="flex flex-col gap-3 sm:flex-row">
              <Link href="/start" className={btn("accent", "lg")}>
                {c("startLearning")}
              </Link>
              <Link href="/signin" className={btn("ghost", "lg", "text-surface hover:bg-[#ffffff1a]")}>
                {c("signIn")}
              </Link>
            </div>
          </div>
        </section>
      </main>
      <PublicFooter />
    </>
  );
}
