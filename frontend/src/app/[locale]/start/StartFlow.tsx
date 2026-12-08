"use client";

import { useLocale } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { JourneyRing } from "@/components/brand/JourneyRing";
import { OtpInput, StepCard } from "@/components/shell/StepCard";
import { Icon } from "@/components/ui/Icon";
import { Chip } from "@/components/ui/Overlay";
import { useRouter } from "@/i18n/navigation";
import { btn, cn } from "@/lib/cn";
import { LIVE, chooseProfile, createSelfProfile, problemMessage, requestOtp, toPhone, verifyOtp } from "@/lib/api/auth";
import { useDemo } from "@/lib/demo/store";

type Step = "lang" | "year" | "contact" | "otp" | "terms" | "who" | "interests" | "parent";

const LANGS = [
  { code: "en", label: "English", sub: "Learn in English" },
  { code: "hi", label: "हिंदी", sub: "हिंदी में सीखें" },
  { code: "mr", label: "मराठी", sub: "मराठीत शिका" },
] as const;

const INTERESTS = ["Science", "Maths", "Money", "Space", "History", "Technology", "Health", "Languages", "Nature"];
const GOALS = ["Understand school topics", "Learn a new skill", "Help my child", "Curiosity"];
const THIS_YEAR = 2026;

export function StartFlow() {
  const params = useSearchParams();
  const locale = useLocale();
  const router = useRouter();
  const demo = useDemo();
  const forFamily = params.get("for") === "family";

  const [step, setStep] = useState<Step>((params.get("step") as Step) || "lang");
  const [year, setYear] = useState<number | null>(null);
  const [month, setMonth] = useState(6);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const [contact, setContact] = useState("");
  const [method, setMethod] = useState<"phone" | "email">("phone");
  const [otp, setOtp] = useState("");
  const [otpError, setOtpError] = useState<string | null>(null);
  const [tries, setTries] = useState(5);
  const [countdown, setCountdown] = useState(30);
  const [agreed, setAgreed] = useState(false);
  const [who, setWho] = useState<"me" | "family" | "teacher">(forFamily ? "family" : "me");
  const [interests, setInterests] = useState<string[]>([]);
  const [goal, setGoal] = useState<string | null>(forFamily ? "Help my child" : null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (step !== "otp" || countdown <= 0) return;
    const t = setTimeout(() => setCountdown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [step, countdown]);

  const total = 5;
  const index: Record<Step, number> = { lang: 1, year: 2, contact: 3, otp: 3, terms: 4, who: 5, interests: 5, parent: 2 };

  const chooseLang = (code: string) => {
    if (code !== locale) {
      router.replace({ pathname: "/start", query: { step: "year", ...(forFamily ? { for: "family" } : {}) } }, { locale: code });
    } else setStep("year");
  };

  const submitYear = () => {
    if (!year) return;
    setStep(THIS_YEAR - year >= 18 ? "contact" : "parent");
  };

  const sendCode = async () => {
    setBusy(true);
    setApiError(null);
    const out = await requestOtp(toPhone(contact));
    setBusy(false);
    if (!out.ok) return setApiError(problemMessage(out.problem));
    setCountdown(out.data.resendAfterSeconds);
    setOtp("");
    setOtpError(null);
    setStep("otp");
  };

  // Live: the code is checked together with the sign-up details, once the terms are accepted.
  const confirmAccount = async () => {
    if (!year) return;
    setBusy(true);
    setApiError(null);
    const out = await verifyOtp(toPhone(contact), otp, { birthYear: year, birthMonth: month, locale: locale as "en" | "hi" | "mr" });
    setBusy(false);
    if (out.ok) return setStep("who");
    if (out.problem.code === "under_18") return setStep("parent");
    if (out.problem.code.startsWith("otp_")) {
      setOtpError(problemMessage(out.problem));
      return setStep("otp");
    }
    setApiError(problemMessage(out.problem));
  };

  const verify = () => {
    if (otp.length < 6) return;
    if (LIVE) {
      setOtpError(null);
      setStep("terms");
      return;
    }
    if (otp === "000000") {
      const left = tries - 1;
      setTries(left);
      setOtpError(`That code doesn't match. ${left} tries left.`);
      return;
    }
    setOtpError(null);
    setStep("terms");
  };

  const finish = async () => {
    if (LIVE && who !== "family") {
      setBusy(true);
      setApiError(null);
      const made = await createSelfProfile(name.trim(), locale as "en" | "hi" | "mr", interests);
      if (!made.ok) {
        setBusy(false);
        return setApiError(problemMessage(made.problem));
      }
      const chosen = await chooseProfile(made.data.id, false);
      setBusy(false);
      if (!chosen.ok) return setApiError(problemMessage(chosen.problem));
    }
    demo.signIn("priya");
    demo.set({ completed: [], progress: {}, goalDone: 0 });
    router.push(who === "family" ? "/parent/add-child" : "/app?first=1");
  };

  return (
    <StepCard
      step={index[step]}
      total={total}
      onBack={
        step === "lang"
          ? undefined
          : () =>
              setStep(
                ({ year: "lang", contact: "year", otp: "contact", terms: "otp", who: "terms", interests: "who", parent: "year" } as Record<Step, Step>)[step],
              )
      }
    >
      {step === "lang" && (
        <>
          <h1 className="text-h2 font-bold text-ink">Choose your language</h1>
          <p className="mt-1 text-text-muted">You can change it any time.</p>
          <div className="mt-6 flex flex-col gap-3">
            {LANGS.map((l) => (
              <button
                key={l.code}
                type="button"
                lang={l.code}
                onClick={() => chooseLang(l.code)}
                className={cn(
                  "flex min-h-16 items-center justify-between rounded-card border-2 px-5 text-left transition hover:border-ink",
                  locale === l.code ? "border-ink bg-ink-soft" : "border-line",
                )}
              >
                <span>
                  <span className="block text-h4 font-bold text-ink">{l.label}</span>
                  <span className="block text-small text-text-muted">{l.sub}</span>
                </span>
                <Icon name="chevronRight" className="text-text-muted" />
              </button>
            ))}
          </div>
        </>
      )}

      {step === "year" && (
        <>
          <h1 className="text-h2 font-bold text-ink">What year were you born?</h1>
          <p className="mt-1 text-text-muted">We ask everyone. It helps us keep younger learners safe.</p>
          <div role="listbox" aria-label="Birth year" className="mt-5 grid max-h-72 grid-cols-3 gap-2 overflow-y-auto rounded-card border border-line bg-surface-2 p-2">
            {Array.from({ length: 90 }, (_, i) => THIS_YEAR - 3 - i).map((y) => (
              <button
                key={y}
                type="button"
                role="option"
                aria-selected={year === y}
                onClick={() => setYear(y)}
                className={cn(
                  "min-h-11 rounded-sm font-semibold tabular-nums transition",
                  year === y ? "bg-ink text-surface" : "bg-surface text-text hover:bg-ink-soft",
                )}
              >
                {y}
              </button>
            ))}
          </div>
          {LIVE && (
            <>
              <label htmlFor="month" className="mt-4 block text-small font-semibold text-text">
                And the month?
              </label>
              <select
                id="month"
                value={month}
                onChange={(e) => setMonth(Number(e.target.value))}
                className="mt-1.5 min-h-12 w-full rounded-card border-2 border-line bg-surface-2 px-3 text-body-lg"
              >
                {Array.from({ length: 12 }, (_, i) => (
                  <option key={i + 1} value={i + 1}>
                    {new Date(2000, i, 1).toLocaleString(locale, { month: "long" })}
                  </option>
                ))}
              </select>
            </>
          )}
          <button type="button" disabled={!year} onClick={submitYear} className={btn("primary", "md", "mt-6 w-full")}>
            Continue
          </button>
          {!LIVE && (
            <p className="mt-3 text-center text-caption text-text-faint">Demo: pick 2008 or earlier for the adult path, later for the under-18 path.</p>
          )}
        </>
      )}

      {step === "parent" && (
        <div className="text-center">
          <div className="mx-auto w-fit">
            <JourneyRing size={80} stroke={12} />
          </div>
          <h1 className="mt-4 text-h2 font-bold text-ink">Ask a parent to set up BALKADU</h1>
          <p className="mt-2 text-text-muted">
            Learners under 18 join through a parent or guardian. Send them this link and they can set up your profile in a few minutes.
          </p>
          <div className="mt-6 flex flex-col gap-3">
            <a
              href={`https://wa.me/?text=${encodeURIComponent("Can you set up BALKADU for me? https://balkadu.in/start?for=family")}`}
              target="_blank"
              rel="noreferrer"
              className={btn("primary", "md")}
            >
              Share on WhatsApp
            </a>
            <button
              type="button"
              className={btn("secondary", "md")}
              onClick={() => {
                try {
                  void navigator.clipboard.writeText("https://balkadu.in/start?for=family");
                } catch {
                  /* ignore */
                }
                setCopied(true);
              }}
            >
              {copied ? "Link copied" : "Copy link"}
            </button>
          </div>
          <p className="mt-4 text-caption text-text-faint">We haven&apos;t saved anything about you.</p>
        </div>
      )}

      {step === "contact" && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (contact.trim().length < 6) return;
            if (LIVE) return void sendCode();
            setCountdown(30);
            setStep("otp");
          }}
        >
          <h1 className="text-h2 font-bold text-ink">{method === "phone" ? "Your mobile number" : "Your email"}</h1>
          <p className="mt-1 text-text-muted">We&apos;ll send a 6-digit code to sign you in. No password needed.</p>
          <label htmlFor="contact" className="mt-6 block text-small font-semibold text-text">
            {method === "phone" ? "Mobile number" : "Email address"}
          </label>
          <div className="bk-field mt-1.5 flex overflow-hidden rounded-card border-2 border-line bg-surface-2 focus-within:border-ink">
            {method === "phone" && <span className="grid place-items-center px-3 font-semibold text-text-muted">+91</span>}
            <input
              id="contact"
              type={method === "phone" ? "tel" : "email"}
              inputMode={method === "phone" ? "numeric" : "email"}
              autoComplete={method === "phone" ? "tel-national" : "email"}
              value={contact}
              onChange={(e) => setContact(e.target.value)}
              className="min-h-12 w-full bg-transparent px-3 text-body-lg outline-none"
              placeholder={method === "phone" ? "98765 43210" : "you@example.com"}
            />
          </div>
          {apiError && (
            <p role="alert" className="mt-3 flex items-center gap-2 text-small font-semibold text-retry">
              <Icon name="info" size={18} /> {apiError}
            </p>
          )}
          <button type="submit" disabled={contact.trim().length < 6 || busy} className={btn("primary", "md", "mt-6 w-full")}>
            {busy ? "Sending…" : "Send code"}
          </button>
          {!LIVE && (
            <button type="button" onClick={() => setMethod((m) => (m === "phone" ? "email" : "phone"))} className="mt-3 w-full text-center text-small font-semibold text-ink underline underline-offset-4">
              {method === "phone" ? "Use email instead" : "Use mobile number instead"}
            </button>
          )}
        </form>
      )}

      {step === "otp" && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            verify();
          }}
        >
          <h1 className="text-h2 font-bold text-ink">Enter the code</h1>
          <p className="mt-1 text-text-muted">
            Sent to {method === "phone" ? `+91 ${contact}` : contact}.
          </p>
          <div className="mt-6">
            <OtpInput value={otp} onChange={setOtp} error={!!otpError} />
          </div>
          {otpError && (
            <p role="alert" className="mt-3 flex items-center gap-2 text-small font-semibold text-retry">
              <Icon name="info" size={18} /> {otpError}
            </p>
          )}
          <button type="submit" disabled={otp.length < 6} className={btn("primary", "md", "mt-6 w-full")}>
            Verify
          </button>
          <p className="mt-4 text-center text-small text-text-muted">
            {countdown > 0 ? (
              <>Resend code in 0:{String(countdown).padStart(2, "0")}</>
            ) : (
              <button type="button" onClick={() => (LIVE ? void sendCode() : setCountdown(30))} className="font-semibold text-ink underline underline-offset-4">
                Resend code
              </button>
            )}
            {!LIVE && (
              <>
                {" · "}
                <button type="button" onClick={() => { setMethod("email"); setStep("contact"); }} className="font-semibold text-ink underline underline-offset-4">
                  Send by email instead
                </button>
              </>
            )}
          </p>
          {!LIVE && <p className="mt-3 text-center text-caption text-text-faint">Demo: any 6 digits work; 000000 shows the error state.</p>}
        </form>
      )}

      {step === "terms" && (
        <>
          <h1 className="text-h2 font-bold text-ink">The short version</h1>
          <ul className="mt-5 space-y-3">
            {[
              ["shield", "We use your data only to run BALKADU for you."],
              ["eye", "No ads. We never sell your data."],
              ["download", "You can download or delete your data at any time."],
              ["sparkles", "Some lessons are made with AI. We label them and review them."],
            ].map(([icon, text]) => (
              <li key={text} className="flex gap-3">
                <Icon name={icon as "shield"} className="mt-0.5 shrink-0 text-success" />
                <span>{text}</span>
              </li>
            ))}
          </ul>
          <a href="#" className="mt-4 inline-block text-small font-semibold text-ink underline underline-offset-4">
            Read the full Terms and Privacy Notice
          </a>
          <label className="mt-6 flex cursor-pointer items-start gap-3 rounded-card bg-surface-2 p-4">
            <input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} className="mt-1 size-5 accent-[var(--bk-color-brand-ink)]" />
            <span className="text-small">I agree to the Terms and Privacy Notice.</span>
          </label>
          {apiError && (
            <p role="alert" className="mt-3 flex items-center gap-2 text-small font-semibold text-retry">
              <Icon name="info" size={18} /> {apiError}
            </p>
          )}
          <button
            type="button"
            disabled={!agreed || busy}
            onClick={() => (LIVE ? void confirmAccount() : setStep("who"))}
            className={btn("primary", "md", "mt-6 w-full")}
          >
            {busy ? "Checking…" : "Agree and continue"}
          </button>
        </>
      )}

      {step === "who" && (
        <>
          <h1 className="text-h2 font-bold text-ink">Who&apos;s learning?</h1>
          <div className="mt-6 flex flex-col gap-3">
            {[
              ["me", "Just me", "Learn anything for yourself.", "sparkles"],
              ["family", "Me and my child(ren)", "Set up safe profiles for your children.", "users"],
              ["teacher", "I'm a teacher", "Explore BALKADU for your class.", "school"],
            ].map(([key, title, sub, icon]) => (
              <button
                key={key}
                type="button"
                aria-pressed={who === key}
                onClick={() => setWho(key as typeof who)}
                className={cn(
                  "flex min-h-16 items-center gap-4 rounded-card border-2 p-4 text-left transition",
                  who === key ? "border-ink bg-ink-soft" : "border-line hover:border-line-strong",
                )}
              >
                <span className="grid size-11 shrink-0 place-items-center rounded-card bg-surface text-ink">
                  <Icon name={icon as "users"} />
                </span>
                <span>
                  <span className="block font-bold text-ink">{title}</span>
                  <span className="block text-small text-text-muted">{sub}</span>
                </span>
              </button>
            ))}
          </div>
          <button type="button" onClick={() => setStep("interests")} className={btn("primary", "md", "mt-6 w-full")}>
            Continue
          </button>
        </>
      )}

      {step === "interests" && (
        <>
          <h1 className="text-h2 font-bold text-ink">What are you curious about?</h1>
          <p className="mt-1 text-text-muted">Optional. Pick a few and we&apos;ll suggest better journeys.</p>
          <div className="mt-5 flex flex-wrap gap-2">
            {INTERESTS.map((i) => (
              <Chip key={i} selected={interests.includes(i)} onClick={() => setInterests((s) => (s.includes(i) ? s.filter((x) => x !== i) : s.length < 3 ? [...s, i] : s))}>
                {i}
              </Chip>
            ))}
          </div>
          {LIVE && who !== "family" && (
            <>
              <label htmlFor="name" className="mt-6 block text-h4 font-bold text-ink">
                What should we call you?
              </label>
              <input
                id="name"
                value={name}
                maxLength={20}
                autoComplete="given-name"
                onChange={(e) => setName(e.target.value)}
                className="mt-2 min-h-12 w-full rounded-card border-2 border-line bg-surface-2 px-3 text-body-lg outline-none focus:border-ink"
              />
            </>
          )}
          <h2 className="mt-6 text-h4 font-bold text-ink">Your goal</h2>
          <div className="mt-3 flex flex-wrap gap-2">
            {GOALS.map((g) => (
              <Chip key={g} selected={goal === g} onClick={() => setGoal(goal === g ? null : g)}>
                {g}
              </Chip>
            ))}
          </div>
          {apiError && (
            <p role="alert" className="mt-4 flex items-center gap-2 text-small font-semibold text-retry">
              <Icon name="info" size={18} /> {apiError}
            </p>
          )}
          <button
            type="button"
            disabled={busy || (LIVE && who !== "family" && name.trim().length < 2)}
            onClick={() => void finish()}
            className={btn("primary", "md", "mt-8 w-full")}
          >
            {busy ? "Setting up…" : who === "family" ? "Next: add your child" : "Start learning"}
          </button>
          {!LIVE && (
            <button type="button" onClick={() => void finish()} className="mt-3 w-full text-center text-small font-semibold text-text-muted underline underline-offset-4">
              Skip for now
            </button>
          )}
        </>
      )}
    </StepCard>
  );
}
