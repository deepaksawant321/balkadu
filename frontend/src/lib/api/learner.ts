import { api, isProblem } from "./client";
import { call, NETWORK, type Outcome } from "./auth";
import { pick } from "./parent";
import type { CatalogueItem } from "@/lib/demo/data";
import type { components } from "./schema";

type Client = typeof api;
export type JourneySummary = components["schemas"]["JourneySummary"];
export type SubjectOut = components["schemas"]["SubjectOut"];

export const listSubjects = (client: Client = api) => call(() => client.GET("/api/v1/content/subjects"));

/** Ready lessons for the active profile's band; `subject` is a subject code. */
export const listCatalogue = (subject?: string | null, client: Client = api) =>
  call(() => client.GET("/api/v1/studio/catalogue", { params: { query: subject ? { subject } : {} } }));

export const toCatalogueItem = (j: JourneySummary): CatalogueItem => ({
  id: j.id,
  title: j.title,
  subject: "",
  minutes: j.estimatedMinutes ?? 10,
  // `ai_reviewed` is AI-made and checked by a person; no label means written by hand.
  source: j.aiLabel === "ai" ? "ai" : "reviewed",
  bands: [j.band],
});

export const subjectChoices = (subjects: SubjectOut[], locale: string) =>
  [...subjects].sort((a, b) => a.sortOrder - b.sortOrder).map((s) => ({ key: s.code, label: pick(s.name, locale) }));

export const isUuid = (s: string) => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(s);

// ---------------------------------------------------------------- learner home
export type Dashboard = components["schemas"]["LearnerDashboard"];
export type Recommendation = components["schemas"]["Recommendation"];
export type SkillMastery = components["schemas"]["SkillMastery"];
export type Rewards = components["schemas"]["RewardsOut"];

export const getMe = (client: Client = api) => call(() => client.GET("/api/v1/auth/me"));

export const getProfile = (profileId: string, client: Client = api) =>
  call(() => client.GET("/api/v1/profiles/{profile_id}", { params: { path: { profile_id: profileId } } }));

export const getDashboard = (profileId: string, client: Client = api) =>
  call(() => client.GET("/api/v1/profiles/{profile_id}/dashboard", { params: { path: { profile_id: profileId } } }));

export const getRecommendations = (profileId: string, client: Client = api) =>
  call(() => client.GET("/api/v1/profiles/{profile_id}/recommendations", { params: { path: { profile_id: profileId } } }));

const text = (v: unknown) => (typeof v === "string" ? v : "");
const num = (v: unknown) => (typeof v === "number" ? v : 0);

/** A "Because…" line from the reason code the server sends, with its figures (FR-M4-08). */
export function reasonText(r: Pick<Recommendation, "reasonCode" | "params">): string {
  const p = r.params;
  switch (r.reasonCode) {
    case "continue_journey":
      return "Pick up where you left off.";
    case "review_due":
      return `Because it's been ${num(p.daysSince)} days since you practised ${text(p.skill)}.`;
    case "practise_shaky":
      return `Because ${text(p.skill)} is still new to you (${Math.round(num(p.score))}).`;
    case "practise_nearly":
      return `Because you're nearly there with ${text(p.skill)} (${Math.round(num(p.score))}).`;
    case "next_skill":
      return `Because you're ready for ${text(p.skill)}.`;
    default:
      return "Picked for you.";
  }
}

export interface HomeRec {
  type: "review" | "practise" | "next";
  title: string;
  reason: string;
  journeyId?: string;
  nodeId?: string;
}

export interface Resume {
  title: string;
  journeyId: string;
  sessionId: string;
}

/** The "Continue" card, if the learner has a journey open. */
export function resumeOf(recs: Recommendation[]): Resume | null {
  const r = recs.find((x) => x.type === "continue" && x.journeyId && x.sessionId);
  return r ? { title: text(r.params.title), journeyId: r.journeyId as string, sessionId: r.sessionId as string } : null;
}

/** The "Up next" cards: everything but the one being continued. */
export function upNext(recs: Recommendation[]): HomeRec[] {
  return recs.flatMap((r) => {
    if (r.type === "continue") return [];
    const title = text(r.params.skill) || text(r.params.title);
    if (!title) return [];
    return [{ type: r.type, title, reason: reasonText(r), journeyId: r.journeyId ?? undefined, nodeId: r.nodeId ?? undefined }];
  });
}

export const skillName = (s: Pick<SkillMastery, "title">, locale: string) => pick(s.title, locale);

// ---------------------------------------------------------------- skills and rewards
export type SkillsOut = components["schemas"]["SkillsOut"];
export type BadgeOut = components["schemas"]["BadgeOut"];

export const getSkills = (profileId: string, client: Client = api) =>
  call(() => client.GET("/api/v1/profiles/{profile_id}/skills", { params: { path: { profile_id: profileId } } }));

export const getRewards = (profileId: string, client: Client = api) =>
  call(() => client.GET("/api/v1/profiles/{profile_id}/rewards", { params: { path: { profile_id: profileId } } }));

/** Tell the server the learner has seen a new badge, so it stops being announced (204: no body). */
export async function markBadgeSeen(profileId: string, code: string, client: Client = api): Promise<Outcome<true>> {
  try {
    const { error } = await client.POST("/api/v1/profiles/{profile_id}/rewards/badges/{code}/seen", { params: { path: { profile_id: profileId, code } } });
    return error === undefined ? { ok: true, data: true } : { ok: false, problem: isProblem(error) ? error : NETWORK };
  } catch {
    return { ok: false, problem: NETWORK };
  }
}

export interface SkillGroup {
  subject: string;
  skills: SkillMastery[];
}

/** Skills grouped by subject code, in the order the subjects are listed; skills with no subject go last. */
export function groupBySubject(skills: SkillMastery[], order: string[]): SkillGroup[] {
  const by = new Map<string, SkillMastery[]>();
  for (const s of skills) by.set(s.subjectCode ?? "", [...(by.get(s.subjectCode ?? "") ?? []), s]);
  const rank = (c: string) => (order.includes(c) ? order.indexOf(c) : c === "" ? order.length + 1 : order.length);
  return [...by.entries()].sort(([a], [b]) => rank(a) - rank(b)).map(([subject, list]) => ({ subject, skills: list }));
}

/** One line telling the learner what a skill needs next. */
export function skillAdvice(s: Pick<SkillMastery, "state" | "nextReviewOn">): string {
  switch (s.state) {
    case "fading":
      return "You mastered this a while ago. A 2-minute review keeps it fresh.";
    case "not_started":
      return "You haven't started this skill yet. It builds on the ones before it.";
    case "mastered":
      return s.nextReviewOn ? `Mastered. We'll check back around ${s.nextReviewOn}.` : "Mastered. Well done.";
    default:
      return "A few more correct answers across two sessions will move this forward.";
  }
}

/** Badges that are earned but not yet seen, to announce. */
export const unseenBadges = (badges: BadgeOut[]) => badges.filter((b) => b.earned && !b.seen);
