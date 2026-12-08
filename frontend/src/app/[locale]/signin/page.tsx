"use client";

import { useState } from "react";

import { OtpInput, StepCard } from "@/components/shell/StepCard";
import { Link, useRouter } from "@/i18n/navigation";
import { btn } from "@/lib/cn";
import { LIVE, problemMessage, requestOtp, toPhone, verifyOtp } from "@/lib/api/auth";
import { useDemo } from "@/lib/demo/store";

// Sign in for returning adults/parents: mobile number → OTP → profile switcher.
export default function SignInPage() {
  const router = useRouter();
  const demo = useDemo();
  const [phone, setPhone] = useState("");
  const [sent, setSent] = useState(false);
  const [otp, setOtp] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const send = async () => {
    setBusy(true);
    setError(null);
    const out = await requestOtp(toPhone(phone));
    setBusy(false);
    if (out.ok) setSent(true);
    else setError(problemMessage(out.problem));
  };

  const verify = async () => {
    setBusy(true);
    setError(null);
    const out = await verifyOtp(toPhone(phone), otp);
    setBusy(false);
    if (!out.ok) return setError(problemMessage(out.problem));
    demo.signIn("priya");
    router.push("/profiles");
  };

  return (
    <StepCard onBack={sent ? () => setSent(false) : undefined}>
      {!sent ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (phone.trim().length < 6) return;
            if (LIVE) void send();
            else setSent(true);
          }}
        >
          <h1 className="text-h2 font-bold text-ink">Welcome back</h1>
          <p className="mt-1 text-text-muted">Sign in with your mobile number.</p>
          <label htmlFor="phone" className="mt-6 block text-small font-semibold">
            Mobile number
          </label>
          <div className="bk-field mt-1.5 flex overflow-hidden rounded-card border-2 border-line bg-surface-2 focus-within:border-ink">
            <span className="grid place-items-center px-3 font-semibold text-text-muted">+91</span>
            <input
              id="phone"
              type="tel"
              inputMode="numeric"
              autoComplete="tel-national"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="min-h-12 w-full bg-transparent px-3 text-body-lg outline-none"
              placeholder="98765 43210"
            />
          </div>
          {error && (
            <p role="alert" className="mt-3 text-small font-semibold text-retry">
              {error}
            </p>
          )}
          <button type="submit" disabled={phone.trim().length < 6 || busy} className={btn("primary", "md", "mt-6 w-full")}>
            {busy ? "Sending…" : "Send code"}
          </button>
          <p className="mt-6 text-center text-small text-text-muted">
            New here?{" "}
            <Link href="/start" className="font-semibold text-ink underline underline-offset-4">
              Start learning
            </Link>
          </p>
          {!LIVE && (
            <p className="mt-2 text-center text-small text-text-muted">
              Teen with a username?{" "}
              <button type="button" className="font-semibold text-ink underline underline-offset-4" onClick={() => { demo.signIn("riya"); router.push("/app"); }}>
                Sign in as Riya (demo)
              </button>
            </p>
          )}
        </form>
      ) : (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (otp.length !== 6) return;
            if (LIVE) return void verify();
            demo.signIn("priya");
            router.push("/profiles");
          }}
        >
          <h1 className="text-h2 font-bold text-ink">Enter the code</h1>
          <p className="mt-1 text-text-muted">Sent to +91 {phone}.{LIVE ? "" : " Demo: any 6 digits."}</p>
          <div className="mt-6">
            <OtpInput value={otp} onChange={setOtp} />
          </div>
          {error && (
            <p role="alert" className="mt-3 text-small font-semibold text-retry">
              {error}
            </p>
          )}
          <button type="submit" disabled={otp.length < 6 || busy} className={btn("primary", "md", "mt-6 w-full")}>
            {busy ? "Checking…" : "Sign in"}
          </button>
        </form>
      )}
    </StepCard>
  );
}
