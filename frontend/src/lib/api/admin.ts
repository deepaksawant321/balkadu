import { api } from "./client";
import { call } from "./auth";
import type { components } from "./schema";

type Client = typeof api;
export type ReviewTask = components["schemas"]["ReviewTaskOut"];
export type ReviewQueue = components["schemas"]["ReviewQueue"];
export type SafetyCase = components["schemas"]["CaseOut"];
export type CaseInbox = components["schemas"]["CaseInbox"];
export type Resolution = components["schemas"]["CaseClose"]["resolution"];

export const TASK_STATUSES = ["open", "in_progress", "approved", "edited", "rejected"] as const;
export type TaskStatus = (typeof TASK_STATUSES)[number];

export const reviewQueue = (status: TaskStatus = "open", reason?: string | null, client: Client = api) =>
  call(() => client.GET("/api/v1/admin/review/tasks", { params: { query: { status, ...(reason ? { reason } : {}), limit: 100 } } }));

export const claimTask = (id: string, client: Client = api) =>
  call(() => client.POST("/api/v1/admin/review/tasks/{task_id}/claim", { params: { path: { task_id: id } } }));

export const decideTask = (id: string, decision: "approve" | "reject", notes: string, client: Client = api) =>
  call(() =>
    client.POST("/api/v1/admin/review/tasks/{task_id}/decision", {
      params: { path: { task_id: id } },
      body: { decision, notes: notes.trim() || null },
    }),
  );

export const caseInbox = (closed = false, client: Client = api) =>
  call(() => client.GET("/api/v1/admin/cases", { params: { query: { closed, limit: 100 } } }));

export const acknowledgeCase = (id: string, client: Client = api) =>
  call(() => client.POST("/api/v1/admin/cases/{case_id}/acknowledge", { params: { path: { case_id: id } } }));

export const closeCase = (id: string, resolution: Resolution, client: Client = api) =>
  call(() => client.POST("/api/v1/admin/cases/{case_id}/close", { params: { path: { case_id: id } }, body: { resolution } }));

export const RESOLUTIONS: { value: Resolution; label: string }[] = [
  { value: "no_issue", label: "No issue found" },
  { value: "parent_contacted", label: "Parent contacted" },
  { value: "content_unpublished", label: "Content unpublished" },
  { value: "policy_updated", label: "Policy updated" },
  { value: "escalated_external", label: "Escalated outside" },
  { value: "other", label: "Other" },
];

/** `ai_low_confidence` → "Ai low confidence". */
export const humanize = (code: string) => {
  const s = code.replace(/_/g, " ").trim();
  return s ? s[0]!.toUpperCase() + s.slice(1) : s;
};

/** A review needs a note when it is rejected (the server refuses a reject without one). */
export const needsNotes = (decision: "approve" | "reject") => decision === "reject";

/** When a case is due, in words. Past due reads "2 h overdue". */
export function dueText(slaDueAt: string, now: number): string {
  const mins = Math.round((new Date(slaDueAt).getTime() - now) / 60000);
  const abs = Math.abs(mins);
  const span = abs >= 1440 ? `${Math.round(abs / 1440)} d` : abs >= 60 ? `${Math.round(abs / 60)} h` : `${abs} min`;
  return mins < 0 ? `${span} overdue` : `due in ${span}`;
}

/** Most urgent first: overdue, then P1 before P3, then the soonest deadline. */
export const byUrgency = (a: SafetyCase, b: SafetyCase) =>
  Number(b.overdue) - Number(a.overdue) || a.priority.localeCompare(b.priority) || a.slaDueAt.localeCompare(b.slaDueAt);

/** Only a staff account may see the admin screens; the server enforces this too. */
export const isStaff = (me: { account: { isStaff: boolean } | null } | null | undefined) => !!me?.account?.isStaff;
