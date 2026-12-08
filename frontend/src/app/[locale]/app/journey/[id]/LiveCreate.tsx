"use client";

import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { JourneyRing } from "@/components/brand/JourneyRing";
import { JourneyCard } from "@/components/learning/Cards";
import { SkinRoot } from "@/components/shell/AppShell";
import { Icon } from "@/components/ui/Icon";
import { Link, useRouter } from "@/i18n/navigation";
import { problemMessage } from "@/lib/api/auth";
import { toCatalogueItem } from "@/lib/api/learner";
import { getJob, isDone, isStopped, jobStatusText, requestJourney, topicStop, type JobOut, type TopicStop } from "@/lib/api/studio";
import { btn, card, cn } from "@/lib/cn";
import { useDemo } from "@/lib/demo/store";

const POLL_MS = 2000;
const GIVE_UP_MS = 5 * 60 * 1000;

type View =
  | { kind: "working"; status: JobOut["status"] | "resolving"; slow: boolean }
  | { kind: "stopped"; text: string; suggestions: JobOut["suggestions"]; refunded: boolean }
  | { kind: "refused"; stop: TopicStop };

/** Typed topic → ready lesson, or a generation job we follow until it is ready or stops. */
export function LiveCreate() {
  const topic = (useSearchParams().get("topic") ?? "").trim();
  // Keyed by topic: picking another one starts from "looking", not the last answer.
  return <CreateTopic key={topic} topic={topic} />;
}

function CreateTopic({ topic }: { topic: string }) {
  const router = useRouter();
  const demo = useDemo();
  const [view, setView] = useState<View>({ kind: "working", status: "resolving", slow: false });
  const started = useRef<string | null>(null);

  useEffect(() => {
    if (!topic || started.current === topic) return;
    started.current = topic;
    let alive = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const t0 = performance.now();

    const open = (journeyId: string) => router.replace(`/app/journey/${journeyId}`);

    const follow = async (jobId: string) => {
      const out = await getJob(jobId);
      if (!alive) return;
      if (!out.ok) {
        // A dropped connection is not the end of the job: try again until we give up.
        if (performance.now() - t0 > GIVE_UP_MS) {
          setView({ kind: "stopped", text: problemMessage(out.problem), suggestions: [], refunded: false });
          return;
        }
        timer = setTimeout(() => void follow(jobId), POLL_MS);
        return;
      }
      const job = out.data;
      if (isDone(job) && job.journeyId) return open(job.journeyId);
      if (isStopped(job) || isDone(job)) {
        setView({
          kind: "stopped",
          text: job.message || "We couldn't finish this journey. It didn't pass our checks, so we won't show it.",
          suggestions: job.suggestions ?? [],
          refunded: !!job.allowanceRefunded,
        });
        return;
      }
      if (performance.now() - t0 > GIVE_UP_MS) {
        setView({ kind: "stopped", text: "This is taking longer than expected. Check back in a little while.", suggestions: [], refunded: false });
        return;
      }
      setView({ kind: "working", status: job.status, slow: performance.now() - t0 > 12000 });
      timer = setTimeout(() => void follow(jobId), POLL_MS);
    };

    void (async () => {
      const out = await requestJourney(topic);
      if (!alive) return;
      if (!out.ok) {
        setView({ kind: "refused", stop: topicStop(out.problem) });
        return;
      }
      if (out.data.resolution === "library") return open(out.data.journey.id);
      setView({ kind: "working", status: out.data.status as JobOut["status"], slow: false });
      void follow(out.data.jobId);
    })();

    return () => {
      alive = false;
      if (timer) clearTimeout(timer);
      // Strict mode runs this once before the real run; allow the real one to start.
      started.current = null;
    };
  }, [topic, router]);

  const again = (choice: string) => router.replace(`/app/journey/new?topic=${encodeURIComponent(choice)}`);

  return (
    <SkinRoot band={demo.profile.band}>
      <header className="flex h-14 items-center gap-2 border-b border-line bg-surface px-2 md:h-16 md:px-4">
        <Link href="/app/learn" aria-label="Exit" className="grid size-11 place-items-center rounded-pill hover:bg-surface-2">
          <Icon name="x" />
        </Link>
        {/* A safety message never repeats what the learner typed. */}
        <p className="truncate font-display font-bold text-ink md:text-h4">{view.kind === "refused" && view.stop.kind === "support" ? "We're here for you" : topic}</p>
      </header>
      <main id="main" className="mx-auto max-w-[680px] px-4 py-10 text-center">
        {!topic ? (
          <Stop title="What would you like to learn?" text="Type a topic on the Learn page to start." />
        ) : view.kind === "working" ? (
          <>
            <div className="mx-auto w-fit">
              <JourneyRing size={140} stroke={11} pulsing />
            </div>
            <h1 className="mt-6 text-h2 font-bold text-ink">Building your journey</h1>
            <p className="mt-2 text-text-muted" aria-live="polite">
              {view.status === "resolving" ? "Looking for your topic…" : jobStatusText(view.status)}
            </p>
            {view.slow && <p className="mt-2 text-small text-text-faint">Still working, this one&apos;s new.</p>}
            <div className={cn(card, "mt-8 space-y-3 p-6 text-left")} aria-hidden="true">
              <div className="bk-pulse h-6 w-2/3 rounded-pill bg-surface-2" />
              <div className="bk-pulse h-4 w-full rounded-pill bg-surface-2" />
              <div className="bk-pulse h-4 w-5/6 rounded-pill bg-surface-2" />
            </div>
          </>
        ) : view.kind === "stopped" ? (
          <Stop title="We couldn't finish this journey" text={view.text}>
            {view.refunded && <p className="mt-2 text-small text-text-muted">Today&apos;s new-journey count was given back.</p>}
            {view.suggestions.length > 0 && (
              <>
                <p className="mt-6 text-small font-semibold text-text">These ready lessons are close</p>
                <div className="mt-3 grid gap-3 text-left sm:grid-cols-2">
                  {view.suggestions.map((s) => (
                    <JourneyCard key={s.id} item={toCatalogueItem(s)} />
                  ))}
                </div>
              </>
            )}
          </Stop>
        ) : (
          <Refused stop={view.stop} onPick={again} />
        )}
      </main>
    </SkinRoot>
  );
}

function Refused({ stop, onPick }: { stop: TopicStop; onPick: (topic: string) => void }) {
  const title =
    stop.kind === "support" ? "You're not alone" : stop.kind === "choose" ? "Which one do you mean?" : stop.kind === "blocked" ? "That's not something we cover" : "We couldn't start that one";
  return (
    <Stop title={title} text={stop.text} tone={stop.kind === "support" ? "support" : "info"}>
      {stop.helplines.length > 0 && (
        <ul className={cn(card, "mx-auto mt-6 max-w-sm divide-y divide-line text-left")}>
          {stop.helplines.map((h) => (
            <li key={h.number} className="flex items-center justify-between gap-3 p-4">
              <span className="font-semibold text-text">{h.name}</span>
              <a href={`tel:${h.number.replace(/\s+/g, "")}`} className="font-display font-bold text-ink underline">
                {h.number}
              </a>
            </li>
          ))}
        </ul>
      )}
      {stop.choices.length > 0 && (
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          {stop.choices.map((c) => (
            <button key={c} type="button" onClick={() => onPick(c)} className={btn("secondary")}>
              {c}
            </button>
          ))}
        </div>
      )}
    </Stop>
  );
}

function Stop({ title, text, tone = "info", children }: { title: string; text: string; tone?: "info" | "support"; children?: React.ReactNode }) {
  return (
    <div className="bk-rise">
      <div className={cn("mx-auto grid size-16 place-items-center rounded-pill", tone === "support" ? "bg-success-soft text-success" : "bg-info-soft text-info")}>
        <Icon name={tone === "support" ? "heart" : "info"} size={32} />
      </div>
      <h1 className="mt-4 text-h2 font-bold text-ink">{title}</h1>
      <p className="mt-2 text-text-muted">{text}</p>
      {children}
      <Link href="/app/learn" className={cn(btn("ghost"), "mt-8 inline-flex")}>
        Back to Learn
      </Link>
    </div>
  );
}
