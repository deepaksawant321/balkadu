import { api } from "./client";
import { call, type Outcome } from "./auth";
import type { ChildStats, Profile } from "@/lib/demo/data";
import type { components } from "./schema";

type Client = typeof api;
export type ProfileOut = components["schemas"]["ProfileOut"];
export type Summary = components["schemas"]["ChildSummary"];
export type ControlsView = components["schemas"]["ControlsView"];
export type ControlsUpdate = components["schemas"]["ControlsUpdate"];

export const listProfiles = (client: Client = api) => call(() => client.GET("/api/v1/profiles"));

export const getSummary = (profileId: string, end?: string, client: Client = api) =>
  call(() =>
    client.GET("/api/v1/profiles/{profile_id}/summary", {
      params: { path: { profile_id: profileId }, query: end ? { end } : {} },
    }),
  );

export const getControls = (profileId: string, client: Client = api) =>
  call(() => client.GET("/api/v1/profiles/{profile_id}/controls", { params: { path: { profile_id: profileId } } }));

export const patchControls = (profileId: string, body: ControlsUpdate, client: Client = api) =>
  call(() => client.PATCH("/api/v1/profiles/{profile_id}/controls", { params: { path: { profile_id: profileId } }, body }));

/** Child profiles that still exist (a profile scheduled for deletion is hidden from the overview). */
export const childrenOf = (profiles: ProfileOut[]) => profiles.filter((p) => p.kind === "child" && p.status !== "pending_deletion");

export function toProfile(p: ProfileOut): Profile {
  return {
    id: p.id,
    name: p.displayName,
    band: p.band as Profile["band"],
    role: "child",
    initial: (p.displayName.trim()[0] ?? "?").toUpperCase(),
    className: p.classLevel ? `Class ${p.classLevel}` : undefined,
  };
}

/** A localised title map → one string, preferring the UI language. */
export const pick = (titles: Record<string, string | null | undefined>, locale: string): string =>
  titles[locale] ?? titles.en ?? Object.values(titles).find((v): v is string => !!v) ?? "";

export function toStats(p: ProfileOut, s: Summary, locale = "en"): ChildStats {
  const help = s.needsHelp[0];
  return {
    id: p.id,
    mastered: s.masteredThisPeriod.length,
    journeys: s.journeysCompletedPeriod,
    minutes: s.dailyMinutes.map((d) => d.minutes),
    needsHelp: help ? pick(help.title, locale) : undefined,
    flags: s.safetyFlagsPeriod,
    consent: p.status === "active" ? "active" : "pending",
  };
}

export type { Outcome };

/** Withdraws consent: the profile stops working now and is deleted after the grace period. */
export const withdrawConsent = (profileId: string, client: Client = api) =>
  call(() => client.POST("/api/v1/profiles/{profile_id}/consent/withdraw", { params: { path: { profile_id: profileId } } }));
