"use client";

import { useState } from "react";

import { LanguageSwitcher } from "@/components/LanguageSwitcher";
import { Icon } from "@/components/ui/Icon";
import { Sheet, Switch, useToast } from "@/components/ui/Overlay";
import { btn, card, cn } from "@/lib/cn";
import { LiveAccount } from "@/components/settings/LiveAccount";
import { LIVE } from "@/lib/api/auth";
import { useDemo } from "@/lib/demo/store";

// Settings & privacy (J10): language, theme, transparency panel for teens, data export/delete.
export default function SettingsPage() {
  const demo = useDemo();
  const toast = useToast();
  const [narration, setNarration] = useState(true);
  const [dataSaver, setDataSaver] = useState(false);
  const [del, setDel] = useState(false);
  const teen = demo.profile.band === "13-17";
  const adult = demo.profile.band === "18+";

  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="text-h2 font-bold text-ink lg:text-h1">Settings</h1>

      <section className={cn(card, "mt-6 p-5")}>
        <h2 className="text-h4 font-bold text-ink">Language</h2>
        <div className="mt-3">
          <LanguageSwitcher />
        </div>
      </section>

      <section className={cn(card, "mt-4 divide-y divide-line px-5")}>
        <Switch
          checked={narration}
          onChange={setNarration}
          label="Read cards aloud"
          description="Show a play button on every explanation card."
        />
        <Switch
          checked={dataSaver}
          onChange={setDataSaver}
          label="Data saver"
          description="Load lighter images and no audio on mobile data."
        />
        {(teen || adult) && (
          <div className="flex items-center justify-between gap-4 py-3">
            <span>
              <span className="block font-semibold">Theme</span>
              <span className="block text-small text-text-muted">
                Follows your device setting.
              </span>
            </span>
            <div className="flex gap-1">
              {(["light", "dark"] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() =>
                    document
                      .querySelector("[data-skin]:not(html)")
                      ?.setAttribute("data-theme", m)
                  }
                  className={btn("secondary", "sm", "capitalize")}
                >
                  <Icon name={m === "light" ? "sun" : "eye"} size={16} /> {m}
                </button>
              ))}
            </div>
          </div>
        )}
      </section>

      {teen && (
        <section className={cn(card, "mt-4 bg-info-soft p-5")}>
          <h2 className="flex items-center gap-2 text-h4 font-bold text-ink">
            <Icon name="eye" /> What my parent sees
          </h2>
          <ul className="mt-3 space-y-2 text-small text-text">
            <li className="flex gap-2">
              <Icon name="check" size={18} className="shrink-0 text-success" />{" "}
              Your skills, journeys and time spent.
            </li>
            <li className="flex gap-2">
              <Icon name="check" size={18} className="shrink-0 text-success" />{" "}
              Topics you explored.
            </li>
            <li className="flex gap-2">
              <Icon name="x" size={18} className="shrink-0 text-text-muted" />{" "}
              Your questions and answers are private (conversation review is
              off).
            </li>
          </ul>
        </section>
      )}

      {LIVE && <LiveAccount />}

      {!LIVE && (
        <section className={cn(card, "mt-4 p-5")}>
          <h2 className="text-h4 font-bold text-ink">Privacy</h2>
          <div className="mt-3 flex flex-col gap-2 sm:flex-row">
            <button
              type="button"
              className={btn("secondary", "md")}
              onClick={() =>
                toast.show("We'll email a download link within a few minutes.")
              }
            >
              <Icon name="download" size={18} /> Download my data
            </button>
            {adult && (
              <button
                type="button"
                className={btn("danger", "md")}
                onClick={() => setDel(true)}
              >
                Delete my account
              </button>
            )}
          </div>
          <button
            type="button"
            onClick={() => {
              demo.reset();
              toast.show("Demo data reset.");
            }}
            className="mt-4 text-small font-semibold text-text-muted underline underline-offset-4"
          >
            Reset demo data
          </button>
        </section>
      )}

      {!LIVE && (
        <Sheet
          open={del}
          onClose={() => setDel(false)}
          title="Delete your account?"
        >
          <p className="text-text">
            You have 3 child profiles. Delete or transfer them first. After
            that, your account is deactivated now and permanently deleted after
            a 7-day grace period.
          </p>
          <div className="mt-6 flex flex-col gap-2">
            <button
              type="button"
              className={btn("danger", "md")}
              onClick={() => {
                setDel(false);
                toast.show(
                  "Manage child profiles from the parent dashboard first.",
                );
              }}
            >
              Continue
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
      )}
      {toast.node}
    </div>
  );
}
