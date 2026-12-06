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

/** Everything held about a profile, as a JSON file (the server sets the file name). */
export const exportData = (profileId: string, client: Client = api) =>
  call(() =>
    client.GET("/api/v1/profiles/{profile_id}/export", {
      params: { path: { profile_id: profileId } },
      parseAs: "blob",
    }),
  );

/** File name for the download, e.g. "balkadu-data-3f2a9c1d-2026-12-06.json". */
export const exportFileName = (profileId: string, now = new Date()) =>
  `balkadu-data-${profileId.slice(0, 8)}-${now.toISOString().slice(0, 10)}.json`;

/** Hands a blob to the browser as a download. */
export function saveBlob(blob: Blob, fileName: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** "Your name" rules: trimmed, 1 to 40 characters. Returns null when it can't be saved. */
export function cleanName(raw: string): string | null {
  const n = raw.trim().replace(/\s+/g, " ");
  return n.length >= 1 && n.length <= 40 ? n : null;
}

/** The grace period's last day, in words. */
export const graceText = (iso: string, locale = "en-IN") =>
  new Date(iso).toLocaleDateString(locale, { day: "numeric", month: "long", year: "numeric" });
