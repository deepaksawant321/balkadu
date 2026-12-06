"use client";

import { useEffect, useState } from "react";

import { Sheet, Switch, useToast } from "@/components/ui/Overlay";
import {
  cleanName,
  deleteAccount,
  exportData,
  exportFileName,
  saveBlob,
  getWeeklyReport,
  graceText,
  setWeeklyReport,
  updateProfile,
  type Language,
} from "@/lib/api/account";
import { problemMessage } from "@/lib/api/auth";
import { getMe, getProfile } from "@/lib/api/learner";
import type { ProfileOut } from "@/lib/api/parent";
import { btn, card, cn } from "@/lib/cn";

const LANGUAGES: { code: Language; label: string }[] = [
  { code: "en", label: "English" },
  { code: "hi", label: "हिंदी" },
  { code: "mr", label: "मराठी" },
];

/** The live account sections of Settings: name, lesson language, weekly report and account deletion. */
export function LiveAccount() {
  const toast = useToast();
  const [profile, setProfile] = useState<ProfileOut | null>(null);
  const [isAccount, setIsAccount] = useState(false);
  const [weekly, setWeekly] = useState<boolean | null>(null);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [del, setDel] = useState(false);
  const [deleted, setDeleted] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      const me = await getMe();
      if (!alive) return;
      if (!me.ok) return setError(problemMessage(me.problem));
      setIsAccount(me.data.kind === "account");
      if (me.data.activeProfileId) {
        const p = await getProfile(me.data.activeProfileId);
        if (!alive) return;
        if (p.ok) {
          setProfile(p.data);
          setName(p.data.displayName);
        } else setError(problemMessage(p.problem));
      }
      if (me.data.kind === "account") {
        const w = await getWeeklyReport();
        if (alive && w.ok) setWeekly(w.data.weeklyReport);
      }
    })();
    return () => {
      alive = false;
    };
  }, []);

  const saveProfile = async (body: {
    displayName?: string;
    preferredLanguage?: Language;
  }) => {
    if (!profile || busy) return;
    setBusy(true);
    const r = await updateProfile(profile.id, body);
    setBusy(false);
    if (!r.ok) return toast.show(problemMessage(r.problem));
    setProfile(r.data);
    setName(r.data.displayName);
    toast.show("Saved.");
  };

  const toggleWeekly = async (on: boolean) => {
    const before = weekly;
    setWeekly(on);
    const r = await setWeeklyReport(on);
    if (!r.ok) {
      setWeekly(before);
      toast.show(problemMessage(r.problem));
    }
  };

  const downloadMine = async () => {
    if (!profile || busy) return;
    setBusy(true);
    const r = await exportData(profile.id);
    setBusy(false);
    if (!r.ok) return toast.show(problemMessage(r.problem));
    saveBlob(r.data as Blob, exportFileName(profile.id));
    toast.show("Your data is downloading.");
  };

  const confirmDelete = async () => {
    setBusy(true);
    const r = await deleteAccount();
    setBusy(false);
    setDel(false);
    if (!r.ok) return toast.show(problemMessage(r.problem));
    setDeleted(graceText(r.data.graceUntil));
  };

  const cleaned = cleanName(name);
  const changed = profile && cleaned && cleaned !== profile.displayName;

  return (
    <>
      {error && (
        <p
          role="alert"
          className="mt-4 rounded-card bg-warning-soft p-4 text-small text-text"
        >
          {error}
        </p>
      )}
      {profile && (
        <section className={cn(card, "mt-4 p-5")}>
          <h2 className="text-h4 font-bold text-ink">About you</h2>
          <form
            className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-end"
            onSubmit={(e) => {
              e.preventDefault();
              if (changed) void saveProfile({ displayName: cleaned });
            }}
          >
            <label className="grow text-small font-semibold text-text">
              Your name
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                maxLength={40}
                className="mt-1 min-h-12 w-full rounded-card border-2 border-line bg-surface px-3 text-body outline-none focus:border-ink"
              />
            </label>
            <button
              type="submit"
              disabled={!changed || busy}
              className={btn("secondary", "md")}
            >
              Save name
            </button>
          </form>
          <fieldset className="mt-4">
            <legend className="text-small font-semibold text-text">
              Lesson language
            </legend>
            <div className="mt-2 flex flex-wrap gap-2">
              {LANGUAGES.map((l) => (
                <button
                  key={l.code}
                  type="button"
                  aria-pressed={profile.preferredLanguage === l.code}
                  disabled={busy}
                  onClick={() =>
                    profile.preferredLanguage !== l.code &&
                    void saveProfile({ preferredLanguage: l.code })
                  }
                  className={btn(
                    profile.preferredLanguage === l.code
                      ? "primary"
                      : "secondary",
                    "sm",
                  )}
                >
                  {l.label}
                </button>
              ))}
            </div>
          </fieldset>
        </section>
      )}

      {isAccount && weekly !== null && (
        <section className={cn(card, "mt-4 px-5")}>
          <Switch
            checked={weekly}
            onChange={(v) => void toggleWeekly(v)}
            label="Weekly report"
            description="A short email each week. The dashboard stays available either way."
          />
        </section>
      )}

      {isAccount && profile && (
        <section className={cn(card, "mt-4 p-5")}>
          <h2 className="text-h4 font-bold text-ink">Download my data</h2>
          <p className="mt-2 text-small text-text-muted">
            A file with everything BALKADU holds about this profile: your
            details, lessons, answers, progress and rewards. Passwords and
            internal notes are not included.
          </p>
          <button
            type="button"
            className={cn(btn("secondary", "md"), "mt-3")}
            disabled={busy}
            onClick={() => void downloadMine()}
          >
            Download my data
          </button>
        </section>
      )}

      {isAccount && (
        <section className={cn(card, "mt-4 p-5")}>
          <h2 className="text-h4 font-bold text-ink">Delete my account</h2>
          {deleted ? (
            <p className="mt-2 text-text" role="status">
              Your account is deactivated. It will be deleted for good after{" "}
              {deleted}.
            </p>
          ) : (
            <>
              <p className="mt-2 text-small text-text-muted">
                Your account is deactivated now and deleted for good after a
                7-day grace period. Delete your children&apos;s profiles first.
              </p>
              <button
                type="button"
                className={cn(btn("danger", "md"), "mt-3")}
                onClick={() => setDel(true)}
              >
                Delete my account
              </button>
            </>
          )}
        </section>
      )}

      <Sheet
        open={del}
        onClose={() => setDel(false)}
        title="Delete your account?"
      >
        <p className="text-text">
          This deactivates your account now. After 7 days it is deleted for
          good, along with your learning history.
        </p>
        <div className="mt-6 flex flex-col gap-2">
          <button
            type="button"
            disabled={busy}
            className={btn("danger", "md")}
            onClick={() => void confirmDelete()}
          >
            Yes, delete my account
          </button>
          <button
            type="button"
            className={btn("ghost", "md")}
            onClick={() => setDel(false)}
          >
            Cancel
          </button>
        </div>
      </Sheet>
      {toast.node}
    </>
  );
}
