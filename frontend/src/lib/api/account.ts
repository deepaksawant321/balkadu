import { api } from "./client";
import { call } from "./auth";
import type { components } from "./schema";

type Client = typeof api;
export type DeletionScheduled = components["schemas"]["DeletionScheduled"];
export type ProfileUpdate = components["schemas"]["ProfileUpdate"];
export type Language = "en" | "hi" | "mr";

export const getWeeklyReport = (client: Client = api) => call(() => client.GET("/api/v1/notifications/preferences"));

export const setWeeklyReport = (weeklyReport: boolean, client: Client = api) =>
  call(() => client.PUT("/api/v1/notifications/preferences", { body: { weeklyReport } }));

export const updateProfile = (profileId: string, body: ProfileUpdate, client: Client = api) =>
  call(() => client.PATCH("/api/v1/profiles/{profile_id}", { params: { path: { profile_id: profileId } }, body }));

/** Deactivates the account now; it is deleted for good after the grace period. */
export const deleteAccount = (client: Client = api) => call(() => client.DELETE("/api/v1/account"));

/** "Your name" rules: trimmed, 1 to 40 characters. Returns null when it can't be saved. */
export function cleanName(raw: string): string | null {
  const n = raw.trim().replace(/\s+/g, " ");
  return n.length >= 1 && n.length <= 40 ? n : null;
}

/** The grace period's last day, in words. */
export const graceText = (iso: string, locale = "en-IN") =>
  new Date(iso).toLocaleDateString(locale, { day: "numeric", month: "long", year: "numeric" });
