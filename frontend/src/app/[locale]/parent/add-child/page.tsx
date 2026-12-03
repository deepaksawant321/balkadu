"use client";

import { useLocale } from "next-intl";
import { useEffect, useState } from "react";

import { OtpInput } from "@/components/shell/StepCard";
import { Icon } from "@/components/ui/Icon";
import { Chip } from "@/components/ui/Overlay";
import { Link } from "@/i18n/navigation";
import { LIVE, problemMessage } from "@/lib/api/auth";
import { createChild, getConsentNotice, LANGUAGE_FOR, MODE_FOR, setLearnerCredential, setParentPin, type Language } from "@/lib/api/family";
import { btn, card, cn } from "@/lib/cn";

// S-PAR-04 · Consent & add child (J2): notice → verification → details → access → controls → done.
const STEPS = ["Consent", "Verify", "Details", "Access", "Controls", "Done"] as const;
const AVATARS = ["bg-success-soft text-success", "bg-marigold-soft text-marigold-text", "bg-info-soft text-info", "bg-ink-soft text-ink"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function bandFor(year: number) {
  const age = 2026 - year;
  if (age < 5) return null;
  if (age <= 8) return "5-8";
  if (age <= 12) return "9-12";
  return "13-17";
}

export default function AddChildPage() {
  const [step, setStep] = useState(0);
  const [school, setSchool] = useState(false);
  const [confirmParent, setConfirmParent] = useState(false);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [month, setMonth] = useState("Jun");
  const [year, setYear] = useState<number>(2016);
  const [lang, setLang] = useState("मराठी");
  const [avatar, setAvatar] = useState(0);
  const [mode, setMode] = useState<"child" | "pin" | "teen">("child");
  const [noticeId, setNoticeId] = useState<string | null>(null);
  const [pin, setPin] = useState("");
  const [secret, setSecret] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<{ username?: string; pending: boolean } | null>(null);
  const uiLocale = useLocale();
  const band = bandFor(year);

  // Live: the notice the parent agrees to is the one the server will check the consent against.
  useEffect(() => {
    if (!LIVE) return;
    const language: Language = uiLocale === "hi" || uiLocale === "mr" ? uiLocale : "en";
    void getConsentNotice(language).then((r) => (r.ok ? setNoticeId(r.data.id) : setError(problemMessage(r.problem))));
  }, [uiLocale]);

  const needsSecret = mode !== "child";
  const accessReady = !LIVE || (mode === "child" ? /^\d{4,6}$/.test(pin) : secret.length >= 6);

  async function create() {
    if (!noticeId || !band) return;
    setBusy(true);
    setError(null);
    const made = await createChild({
      displayName: name.trim(),
      birthYear: year,
      birthMonth: MONTHS.indexOf(month) + 1,
      preferredLanguage: LANGUAGE_FOR[lang] ?? "en",
      avatarKey: `avatar_${avatar + 1}`,
      accessMode: MODE_FOR[mode],
      noticeId,
      shareWithSchool: school,
    });
    if (!made.ok) {
      setBusy(false);
      setError(problemMessage(made.problem));
      return;
    }
    const profile = made.data;
    const next = mode === "child" ? await setParentPin(pin) : await setLearnerCredential(profile.id, secret);
    setBusy(false);
    const username = next.ok && typeof next.data === "object" ? next.data.username : undefined;
    if (!next.ok) {
      // The profile exists; say so, so the parent doesn't add the child twice.
      setError(`${display}'s profile was created, but ${problemMessage(next.problem)} Set the sign-in from their profile.`);
      setCreated({ pending: profile.status !== "active" });
      setStep(5);
      return;
    }
    setCreated({ username, pending: profile.status !== "active" });
    setStep(5);
  }
  const display = name.trim() || "your child";

  const canNext = [confirmParent && (!LIVE || !!noticeId), LIVE || code.length === 6, name.trim().length > 0 && !!band, accessReady, true, false][step] && !busy;

  return (
    <div className="mx-auto max-w-[560px]">
      <Link href="/parent" className="inline-flex min-h-11 items-center gap-1 text-small font-semibold text-text-muted hover:text-ink">
        <Icon name="arrowLeft" size={18} /> Family
      </Link>
      <h1 className="mt-2 text-h2 font-bold text-ink">Add a child</h1>
      <ol className="mt-4 flex gap-1.5" aria-label={`Step ${step + 1} of ${STEPS.length}: ${STEPS[step]}`}>
        {STEPS.map((s, i) => (
          <li key={s} className="flex-1">
            <span className={cn("block h-1.5 rounded-pill", i <= step ? "bg-ink" : "bg-line")} />
            <span className={cn("mt-1 hidden text-caption sm:block", i === step ? "font-bold text-ink" : "text-text-faint")}>{s}</span>
          </li>
        ))}
      </ol>

      <div key={step} className={cn(card, "bk-rise mt-6 p-5 sm:p-7")}>
        {step === 0 && (
          <>
            <h2 className="text-h3 font-bold text-ink">Your consent, in plain words</h2>
            <p className="mt-2 text-text-muted">To create a profile for a child, we need your permission as their parent or guardian.</p>
            <ul className="mt-5 space-y-3">
              <li className="flex items-start gap-3 rounded-card bg-surface-2 p-3">
                <input type="checkbox" checked disabled className="mt-1 size-5" aria-label="Learning service (required)" />
                <span>
                  <span className="block font-semibold">Learning service <span className="text-caption text-text-muted">· required</span></span>
                  <span className="block text-small text-text-muted">Store progress, answers and skills so lessons fit your child.</span>
                </span>
              </li>
              <li className="flex items-start gap-3 rounded-card bg-surface-2 p-3">
                <input type="checkbox" checked disabled className="mt-1 size-5" aria-label="Parent reports (required)" />
                <span>
                  <span className="block font-semibold">Parent reports <span className="text-caption text-text-muted">· required</span></span>
                  <span className="block text-small text-text-muted">Show you what they learned and any safety flags.</span>
                </span>
              </li>
              <li>
                <label className="flex cursor-pointer items-start gap-3 rounded-card border border-line p-3">
                  <input type="checkbox" checked={school} onChange={(e) => setSchool(e.target.checked)} className="mt-1 size-5 accent-[var(--bk-color-brand-ink)]" />
                  <span>
                    <span className="block font-semibold">Share progress with school <span className="text-caption text-text-muted">· optional</span></span>
                    <span className="block text-small text-text-muted">Only skill summaries, never questions or conversations.</span>
                  </span>
                </label>
              </li>
            </ul>
            <p className="mt-4 text-small text-text-muted">We never use children&apos;s data for ads or to train AI. You can withdraw consent at any time.</p>
            <label className="mt-5 flex cursor-pointer items-start gap-3 rounded-card bg-ink-soft p-4">
              <input type="checkbox" checked={confirmParent} onChange={(e) => setConfirmParent(e.target.checked)} className="mt-1 size-5 accent-[var(--bk-color-brand-ink)]" />
              <span className="font-semibold text-ink">I am this child&apos;s parent or legal guardian, and I agree.</span>
            </label>
          </>
        )}

        {step === 1 && (
          <>
            <h2 className="text-h3 font-bold text-ink">Verify it&apos;s you</h2>
            {LIVE ? (
              <>
                <p className="mt-2 text-text-muted">You signed in with a code sent to your mobile number, so we know it&apos;s you.</p>
                <p className="mt-3 text-caption text-text-faint">The final verification method is pending legal review.</p>
              </>
            ) : (
              <>
                <p className="mt-2 text-text-muted">We sent a 6-digit code to your registered mobile number ending in 3210.</p>
                <div className="mt-6">
                  <OtpInput value={code} onChange={setCode} />
                </div>
                <p className="mt-3 text-caption text-text-faint">Demo: any 6 digits. The final verification method is pending legal review.</p>
              </>
            )}
          </>
        )}

        {step === 2 && (
          <>
            <h2 className="text-h3 font-bold text-ink">About your child</h2>
            <label htmlFor="nick" className="mt-5 block text-small font-semibold">
              First name or nickname
            </label>
            <input id="nick" value={name} onChange={(e) => setName(e.target.value)} maxLength={20} className="mt-1.5 min-h-12 w-full rounded-card border-2 border-line bg-surface-2 px-3 outline-none focus:border-ink" />
            <p className="mt-1 text-caption text-text-muted">No surname needed.</p>
            <div className="mt-4 grid grid-cols-2 gap-3">
              <label className="block text-small font-semibold">
                Birth month
                <select value={month} onChange={(e) => setMonth(e.target.value)} className="mt-1.5 min-h-12 w-full rounded-card border-2 border-line bg-surface-2 px-3">
                  {MONTHS.map((m) => (
                    <option key={m}>{m}</option>
                  ))}
                </select>
              </label>
              <label className="block text-small font-semibold">
                Birth year
                <select value={year} onChange={(e) => setYear(Number(e.target.value))} className="mt-1.5 min-h-12 w-full rounded-card border-2 border-line bg-surface-2 px-3">
                  {Array.from({ length: 16 }, (_, i) => 2023 - i).map((y) => (
                    <option key={y}>{y}</option>
                  ))}
                </select>
              </label>
            </div>
            {!band && <p className="mt-2 text-small font-semibold text-retry">BALKADU is for children aged 5 and up.</p>}
            <p className="mt-4 text-small font-semibold">Language</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {["English", "हिंदी", "मराठी"].map((l) => (
                <Chip key={l} selected={lang === l} onClick={() => setLang(l)}>
                  {l}
                </Chip>
              ))}
            </div>
            <p className="mt-4 text-small font-semibold">Avatar</p>
            <div className="mt-2 flex gap-3">
              {AVATARS.map((a, i) => (
                <button key={a} type="button" aria-pressed={avatar === i} aria-label={`Avatar ${i + 1}`} onClick={() => setAvatar(i)} className={cn("grid size-14 place-items-center rounded-pill font-display text-h3 font-bold", a, avatar === i && "ring-4 ring-ink ring-offset-2")}>
                  {(name.trim()[0] ?? "?").toUpperCase()}
                </button>
              ))}
            </div>
          </>
        )}

        {step === 3 && (
          <>
            <h2 className="text-h3 font-bold text-ink">How will {display} sign in?</h2>
            <div className="mt-5 flex flex-col gap-3">
              {(
                [
                  ["child", "Child mode on this device", "You start it from your profile. Leaving needs your PIN.", band !== "13-17"],
                  ["pin", "Username and PIN", "For their own or a shared device.", band === "9-12"],
                  ["teen", "Teen login", "Username and a password they set at first login.", band === "13-17"],
                ] as const
              )
                .filter(([, , , ok]) => ok)
                .map(([k, t, d]) => (
                  <button key={k} type="button" aria-pressed={mode === k} onClick={() => setMode(k)} className={cn("rounded-card border-2 p-4 text-left", mode === k ? "border-ink bg-ink-soft" : "border-line")}>
                    <span className="block font-bold text-ink">{t}</span>
                    <span className="block text-small text-text-muted">{d}</span>
                  </button>
                ))}
            </div>
            {LIVE && (
              <div className="mt-5">
                <label htmlFor="secret" className="block text-small font-semibold">
                  {needsSecret ? `${display}'s ${mode === "teen" ? "password" : "PIN"} (6 or more characters)` : "Your parent PIN (4 to 6 digits)"}
                </label>
                <input
                  id="secret"
                  type="password"
                  inputMode={mode === "teen" ? "text" : "numeric"}
                  autoComplete="new-password"
                  value={needsSecret ? secret : pin}
                  onChange={(e) => (needsSecret ? setSecret(e.target.value) : setPin(e.target.value.replace(/\D/g, "").slice(0, 6)))}
                  className="mt-1.5 min-h-12 w-full rounded-card border-2 border-line bg-surface-2 px-3 outline-none focus:border-ink"
                />
                <p className="mt-1 text-caption text-text-muted">
                  {needsSecret ? "We'll make a username for you to share." : "You'll need this PIN to leave child mode."}
                </p>
              </div>
            )}
          </>
        )}

        {step === 4 && (
          <>
            <h2 className="text-h3 font-bold text-ink">Starting controls for {display}</h2>
            <p className="mt-2 text-text-muted">Recommended for age {band}. You can change these any time.</p>
            {LIVE && <p className="mt-3 text-small text-text-muted">We&apos;ll apply the defaults for this age. Change any of them from {display}&apos;s controls once the profile exists.</p>}
            {!LIVE && <dl className="mt-5 divide-y divide-line rounded-card border border-line">
              {[
                ["Daily time limit", band === "5-8" ? "20 min" : band === "9-12" ? "45 min" : "60 min"],
                ["AI questions per day", band === "13-17" ? "5" : "None under 13"],
                ["New AI-made journeys", band === "5-8" ? "Off" : "On, 2 a day"],
                ["Blocked topics", "Violence, Relationships"],
                ["Weekly email report", "On"],
              ].map(([k, v]) => (
                <div key={k} className="flex justify-between gap-4 px-4 py-3">
                  <dt className="text-text">{k}</dt>
                  <dd className="text-right font-semibold text-ink">{v}</dd>
                </div>
              ))}
            </dl>}
          </>
        )}

        {step === 5 && (
          <div className="text-center">
            <span className={cn("mx-auto grid size-20 place-items-center rounded-pill font-display text-h1 font-bold", AVATARS[avatar])}>{(name.trim()[0] ?? "?").toUpperCase()}</span>
            <h2 className="mt-4 text-h2 font-bold text-ink">{display}&apos;s profile is ready</h2>
            {created?.pending && <p className="mt-2 font-semibold text-retry">{display}&apos;s profile is waiting for your consent to be verified.</p>}
            {created?.username && <p className="mt-2 text-text-muted">Username: <span className="font-bold text-ink">{created.username}</span></p>}
            <p className="mt-2 text-text-muted">{mode === "child" ? `Hand the device to ${display} and start child mode from your profile switcher.` : `Share the login details with ${display}.`}</p>
            <div className="mt-6 flex flex-col gap-2">
              <Link href="/profiles" className={btn("primary", "md")}>
                Hand the device to {display}
              </Link>
              <Link href="/parent" className={btn("ghost", "md")}>
                Go to the family dashboard
              </Link>
            </div>
            {!LIVE && <p className="mt-4 text-caption text-text-faint">Demo: the new profile isn&apos;t saved; the sample children are used.</p>}
          </div>
        )}

        {error && <p role="alert" className="mt-5 text-small font-semibold text-retry">{error}</p>}
        {step < 5 && (
          <div className="mt-7 flex gap-2">
            {step > 0 && (
              <button type="button" onClick={() => setStep(step - 1)} className={btn("secondary", "md")}>
                Back
              </button>
            )}
            <button type="button" disabled={!canNext} onClick={() => { if (step === 4 && LIVE) { void create(); return; } if (step === 2) setMode(band === "13-17" ? "teen" : "child"); setStep(step + 1); }} className={btn("primary", "md", "flex-1")}>
              {step === 0 ? "Agree and continue" : step === 4 ? "Create profile" : "Continue"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
