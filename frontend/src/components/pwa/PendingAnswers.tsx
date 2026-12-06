"use client";

import { useCallback, useEffect, useState } from "react";

import { useOnline } from "@/components/pwa/OfflineBanner";
import { LIVE } from "@/lib/api/auth";
import { getMe } from "@/lib/api/learner";
import { submitAttempt } from "@/lib/api/studio";
import { flushAnswers, usePendingCount, type FlushReport, type PendingAnswer } from "@/lib/offline/answers";
import { btn } from "@/lib/cn";

const RETRY_MS = 60_000;
const nowMs = () => Date.now();

/** Sends one kept answer, as the learner gave it (same key, same time). */
export const sendKept = (a: PendingAnswer) =>
  submitAttempt(
    { sessionId: a.sessionId, itemId: a.itemId, attemptNo: a.attemptNo, response: a.response, hintsUsed: a.hintsUsed, timeMs: a.timeMs ?? undefined, answeredAt: a.answeredAt },
    a.key,
  );

const plural = (n: number) => `${n} saved answer${n === 1 ? "" : "s"}`;

/** Answers kept on this device while offline: sends them when the connection is back and says what happened. */
export function PendingAnswers() {
  const count = usePendingCount();
  const online = useOnline();
  const [busy, setBusy] = useState(false);
  const [report, setReport] = useState<FlushReport | null>(null);
  const [others, setOthers] = useState(0);

  const run = useCallback(async () => {
    // Who is signed in decides whose answers may go. If that can't be found out, wait.
    const me = await getMe();
    if (!me.ok) return;
    const r = await flushAnswers(sendKept, nowMs(), me.data.activeProfileId);
    setOthers(r.other);
    if (r.sent > 0 || r.dropped > 0) setReport(r);
  }, []);

  const send = async () => {
    setBusy(true);
    await run();
    setBusy(false);
  };

  // Try when the app opens with answers waiting, when the connection returns, and now and then if the server was busy.
  const waiting = count > 0;
  useEffect(() => {
    if (!LIVE || !online || !waiting) return;
    const first = setTimeout(() => void run(), 0);
    const t = setInterval(() => void run(), RETRY_MS);
    return () => {
      clearTimeout(first);
      clearInterval(t);
    };
  }, [online, waiting, run]);

  if (!LIVE) return null;
  if (count === 0 && !report) return null;
  const mine = count - others;

  return (
    <div role="status" className="flex flex-wrap items-center justify-center gap-3 bg-info-soft px-4 py-2 text-center text-small font-semibold text-text">
      {count > 0 ? (
        <>
          <span>
            {mine > 0 || !online
              ? `${plural(count)} on this device ${online ? "are being sent." : "will be checked when you're back online."}`
              : `${plural(count)} on this device wait for the learner who gave ${count === 1 ? "it" : "them"} to sign in.`}
          </span>
          {online && mine > 0 && (
            <button type="button" disabled={busy} onClick={() => void send()} className={btn("ghost", "sm")}>
              Send now
            </button>
          )}
        </>
      ) : (
        report && (
          <>
            <span>
              {report.sent > 0 ? `Your saved answers were checked${report.xp > 0 ? `: +${report.xp} XP` : ""}.` : "Some saved answers could not be checked."}
              {report.sent > 0 && report.dropped > 0 && ` ${report.dropped} could not be counted.`}
            </span>
            <button type="button" onClick={() => setReport(null)} className={btn("ghost", "sm")}>
              Dismiss
            </button>
          </>
        )
      )}
    </div>
  );
}
