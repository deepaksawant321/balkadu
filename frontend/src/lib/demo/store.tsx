"use client";

// Client-side demo state so the whole journey is clickable without the backend.
// Persisted to localStorage per browser; every read/write is guarded (private mode etc.).

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { PROFILES, type Profile } from "./data";

export interface Controls {
  minutes: number;
  questions: number;
  newJourneys: boolean;
  blocked: string[];
  weeklyEmail: boolean;
  review: boolean;
}

interface State {
  signedIn: boolean;
  activeId: string;
  xp: number;
  badges: string[];
  completed: string[];
  progress: Record<string, number>;
  questionsLeft: number;
  newJourneysLeft: number;
  hideGame: boolean;
  goalDone: number;
  controls: Record<string, Controls>;
  stickers: number;
}

const INITIAL: State = {
  signedIn: false,
  activeId: "priya",
  xp: 540,
  badges: ["curious", "reader"],
  completed: [],
  progress: { "comparing-fractions": 3 },
  questionsLeft: 4,
  newJourneysLeft: 2,
  hideGame: false,
  goalDone: 2,
  stickers: 3,
  controls: {
    aarav: { minutes: 45, questions: 0, newJourneys: true, blocked: ["violence"], weeklyEmail: true, review: false },
    meera: { minutes: 20, questions: 0, newJourneys: false, blocked: ["violence", "romance"], weeklyEmail: true, review: false },
    riya: { minutes: 60, questions: 5, newJourneys: true, blocked: [], weeklyEmail: true, review: false },
  },
};

const KEY = "bk-demo-v1";

interface Store extends State {
  profile: Profile;
  set: (patch: Partial<State>) => void;
  signIn: (activeId?: string) => void;
  signOut: () => void;
  setProgress: (journeyId: string, step: number) => void;
  completeJourney: (journeyId: string, xp: number) => string[];
  setControls: (childId: string, patch: Partial<Controls>) => void;
  reset: () => void;
}

const Ctx = createContext<Store | null>(null);

export function DemoProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<State>(INITIAL);

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(KEY);
      // eslint-disable-next-line react-hooks/set-state-in-effect -- hydrate once from storage after mount
      if (raw) setState({ ...INITIAL, ...(JSON.parse(raw) as Partial<State>) });
    } catch {
      /* storage unavailable: keep defaults */
    }
  }, []);

  const save = useCallback((next: State) => {
    try {
      window.localStorage.setItem(KEY, JSON.stringify(next));
    } catch {
      /* ignore */
    }
    return next;
  }, []);

  const set = useCallback((patch: Partial<State>) => setState((s) => save({ ...s, ...patch })), [save]);

  const store = useMemo<Store>(() => {
    const profile = PROFILES.find((p) => p.id === state.activeId) ?? PROFILES[0];
    return {
      ...state,
      profile,
      set,
      signIn: (activeId = "priya") => set({ signedIn: true, activeId }),
      signOut: () => set({ signedIn: false, activeId: "priya" }),
      setProgress: (journeyId, step) =>
        setState((s) => save({ ...s, progress: { ...s.progress, [journeyId]: step } })),
      completeJourney: (journeyId, xp) => {
        if (state.completed.includes(journeyId)) return [];
        const unlocked = state.badges.includes("first-journey") ? [] : ["first-journey"];
        set({
          xp: state.xp + xp,
          badges: [...state.badges, ...unlocked],
          completed: [...state.completed, journeyId],
          goalDone: Math.min(3, state.goalDone + 1),
        });
        return unlocked;
      },
      setControls: (childId, patch) =>
        setState((s) => {
          const current = s.controls[childId];
          if (!current) return s;
          return save({ ...s, controls: { ...s.controls, [childId]: { ...current, ...patch } } });
        }),
      reset: () => setState(save({ ...INITIAL, signedIn: state.signedIn })),
    };
  }, [state, set, save]);

  return <Ctx.Provider value={store}>{children}</Ctx.Provider>;
}

export function useDemo(): Store {
  const s = useContext(Ctx);
  if (!s) throw new Error("useDemo must be used inside <DemoProvider>");
  return s;
}

export const XP_PER_LEVEL = 800;
export function levelOf(xp: number) {
  return { level: 6 + Math.floor(xp / XP_PER_LEVEL) + 1, into: xp % XP_PER_LEVEL };
}
