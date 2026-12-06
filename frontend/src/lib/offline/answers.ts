import { useSyncExternalStore } from "react";

import type { Outcome } from "@/lib/api/auth";
import type { AttemptResult } from "@/lib/api/studio";

/** An answer given with no connection, kept on this device until it can be sent. */
export interface PendingAnswer {
  /** The Idempotency-Key: sending the same answer twice gives back the first result. */
  key: string;
  sessionId: string;
  itemId: string;
  attemptNo: 1 | 2;
  response: Record<string, unknown>;
  hintsUsed: number;
  timeMs: number | null;
  /** When the learner answered (ISO). The server accepts up to 30 days back. */
  answeredAt: string;
  /** Who gave the answer, when known. It is only sent while that learner is the active profile. */
  profileId?: string | null;
}

const STORE = "balkadu.pendingAnswers.v1";
const CHANGED = "balkadu:pending-answers";
export const MAX_PENDING = 200;
const MAX_AGE_MS = 30 * 24 * 60 * 60 * 1000;

const isPending = (v: unknown): v is PendingAnswer => {
  if (!v || typeof v !== "object") return false;
  const o = v as Record<string, unknown>;
  return (
    typeof o.key === "string" &&
    typeof o.sessionId === "string" &&
    typeof o.itemId === "string" &&
    (o.attemptNo === 1 || o.attemptNo === 2) &&
    !!o.response &&
    typeof o.response === "object" &&
    typeof o.hintsUsed === "number" &&
    typeof o.answeredAt === "string"
  );
};

function read(): PendingAnswer[] {
  try {
    const raw = localStorage.getItem(STORE);
    const list: unknown = raw ? JSON.parse(raw) : [];
    return Array.isArray(list) ? list.filter(isPending) : [];
  } catch {
    return [];
  }
}

function write(list: PendingAnswer[]): boolean {
  try {
    if (list.length === 0) localStorage.removeItem(STORE);
    else localStorage.setItem(STORE, JSON.stringify(list));
    window.dispatchEvent(new Event(CHANGED));
    return true;
  } catch {
    return false;
  }
}

/** Keeps an answer for later. False when it could not be kept (storage full or blocked, or too many waiting). */
export function queueAnswer(a: PendingAnswer): boolean {
  const list = read();
  if (list.some((x) => x.key === a.key)) return true;
  if (list.length >= MAX_PENDING) return false;
  return write([...list, a]);
}

export const pendingCount = () => read().length;

/** What a send-everything pass did. */
export interface FlushReport {
  sent: number;
  /** Answers the server refused for good (for example, the lesson is gone), so they were let go. */
  dropped: number;
  left: number;
  /** Kept answers that belong to a different learner than the one signed in now; they wait for that learner. */
  other: number;
  xp: number;
  badges: string[];
}

export type SendAnswer = (a: PendingAnswer) => Promise<Outcome<AttemptResult>>;

/** Whether a refusal will never get better by trying again. A dropped connection, a signed-out device, a busy
 *  server or a rate limit are worth another go later; anything else the server said no to is final. */
const final = (status: number) => status >= 400 && status < 500 && status !== 401 && status !== 408 && status !== 429;

let running: Promise<FlushReport> | null = null;

/** Takes one answer off the list, reading it fresh so an answer kept while a send is under way is not lost. */
const remove = (key: string) => write(read().filter((x) => x.key !== key));

/** Sends the waiting answers oldest first and stops at the first one that should wait. `active` is who is signed in
 *  now: answers given by someone else are left for them. One pass at a time. */
export function flushAnswers(send: SendAnswer, now: number, active: string | null = null): Promise<FlushReport> {
  if (running) return running;
  running = (async () => {
    const report: FlushReport = { sent: 0, dropped: 0, left: 0, other: 0, xp: 0, badges: [] };
    const done = () => {
      report.left = pendingCount();
      return report;
    };
    for (const old of read().filter((a) => now - Date.parse(a.answeredAt) > MAX_AGE_MS)) {
      remove(old.key);
      report.dropped++;
    }
    const seen = new Set<string>();
    for (let next = read()[0]; next; next = read().find((a) => !seen.has(a.key))) {
      seen.add(next.key);
      if (next.profileId && next.profileId !== active) {
        report.other++;
        continue;
      }
      const r = await send(next);
      if (r.ok) {
        report.sent++;
        report.xp += r.data.xpAwarded ?? 0;
        for (const b of r.data.badges ?? []) if (!report.badges.includes(b)) report.badges.push(b);
      } else if (final(r.problem.status)) {
        report.dropped++;
      } else {
        return done();
      }
      // If the list can't be written, stop rather than send the same answer round and round.
      if (!remove(next.key)) return done();
    }
    return done();
  })().finally(() => {
    running = null;
  });
  return running;
}

const subscribe = (cb: () => void) => {
  window.addEventListener(CHANGED, cb);
  window.addEventListener("storage", cb);
  return () => {
    window.removeEventListener(CHANGED, cb);
    window.removeEventListener("storage", cb);
  };
};

/** How many answers are waiting (0 on the server render). */
export const usePendingCount = () => useSyncExternalStore(subscribe, pendingCount, () => 0);
