"use client";

import { useEffect, useState } from "react";

import { LIVE, problemMessage, signOut as endSession } from "@/lib/api/auth";
import { getMe, getProfile } from "@/lib/api/learner";
import type { Profile } from "@/lib/demo/data";
import { useDemo } from "@/lib/demo/store";
import { useRouter } from "@/i18n/navigation";

export type ShellProfile = Pick<Profile, "id" | "name" | "band" | "initial">;

const UNKNOWN: ShellProfile = { id: "", name: "", band: "18+", initial: "" };

/** Who the app shell is showing: the demo profile, or in live mode the session's active profile.
 * `refreshKey` reloads it, so a switched or renamed profile shows on the next page. */
export function useShellProfile(refreshKey: string): ShellProfile {
  const demo = useDemo();
  const [live, setLive] = useState<ShellProfile>(UNKNOWN);

  useEffect(() => {
    if (!LIVE) return;
    let cancelled = false;
    (async () => {
      const me = await getMe();
      if (!me.ok) return;
      const id = me.data.activeProfileId ?? me.data.learnerProfileId;
      if (!id) return;
      const found = await getProfile(id);
      if (cancelled || !found.ok) return;
      const name = found.data.displayName;
      setLive({ id, name, band: found.data.band as ShellProfile["band"], initial: Array.from(name)[0]?.toUpperCase() ?? "" });
    })();
    return () => {
      cancelled = true;
    };
  }, [refreshKey]);

  return LIVE ? live : demo.profile;
}

/** Sign out. In live mode the server session is ended first; if that fails, nothing is cleared
 * and `error` says why, so a shared device is never left signed in unnoticed. */
export function useSignOut() {
  const demo = useDemo();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);

  const signOut = async () => {
    setError(null);
    if (LIVE) {
      const out = await endSession();
      if (!out.ok) return setError(`You're still signed in. ${problemMessage(out.problem)}`);
    }
    demo.signOut();
    router.push("/");
  };

  return { signOut, error };
}
