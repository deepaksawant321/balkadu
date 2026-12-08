import { api, isProblem, type Problem } from "./client";

/** `NEXT_PUBLIC_API_MODE=live` talks to the FastAPI backend; anything else keeps the clickable demo. */
export const LIVE = process.env.NEXT_PUBLIC_API_MODE === "live";
/** Must match the backend's BALKADU_TERMS_VERSION. */
export const TERMS_VERSION = process.env.NEXT_PUBLIC_TERMS_VERSION ?? "2026-11";

export type Outcome<T> = { ok: true; data: T } | { ok: false; problem: Problem };
type Client = typeof api;

/** "98765 43210", "+91 98765-43210" or "09876543210" → "+919876543210". The backend validates for real. */
export function toPhone(raw: string): string {
  const digits = raw.replace(/\D/g, "");
  const national = digits.length > 10 ? digits.slice(-10) : digits;
  return `+91${national}`;
}

export const NETWORK: Problem = {
  type: "about:blank",
  title: "Network error",
  status: 0,
  code: "network_error",
  detail: "We couldn't reach BALKADU. Check your connection and try again.",
};

function problemOf(error: unknown): Problem {
  return isProblem(error) ? error : { ...NETWORK, code: "unexpected_error", detail: "Something went wrong. Please try again." };
}

export async function call<T>(run: () => Promise<{ data?: T; error?: unknown }>): Promise<Outcome<T>> {
  try {
    const { data, error } = await run();
    if (error !== undefined || data === undefined) return { ok: false, problem: problemOf(error) };
    return { ok: true, data };
  } catch {
    return { ok: false, problem: NETWORK };
  }
}

export const requestOtp = (phone: string, client: Client = api) =>
  call(() => client.POST("/api/v1/auth/otp/request", { body: { phone } }));

export interface SignupInput {
  birthYear: number;
  birthMonth: number;
  locale: "en" | "hi" | "mr";
}

/** With `signup` the code also creates the account; without it, an unknown number gets `signup_required`. */
export const verifyOtp = (phone: string, code: string, signup?: SignupInput, client: Client = api) =>
  call(() =>
    client.POST("/api/v1/auth/otp/verify", {
      body: {
        phone,
        code,
        cancelDeletion: false,
        signup: signup ? { ...signup, acceptTerms: true, termsVersion: TERMS_VERSION } : null,
      },
    }),
  );

export const createSelfProfile = (
  displayName: string,
  preferredLanguage: "en" | "hi" | "mr",
  interests: string[],
  client: Client = api,
) => call(() => client.POST("/api/v1/profiles/self", { body: { displayName, preferredLanguage, interests } }));

export const chooseProfile = async (profileId: string, childMode: boolean, client: Client = api): Promise<Outcome<true>> => {
  try {
    const { error } = await client.POST("/api/v1/session/active-profile", { body: { profileId, childMode } });
    return error === undefined ? { ok: true, data: true } : { ok: false, problem: problemOf(error) };
  } catch {
    return { ok: false, problem: NETWORK };
  }
};

/** Ends this session on the server. A session that is already gone (401) counts as signed out. */
export const signOut = async (client: Client = api): Promise<Outcome<true>> => {
  try {
    const { error, response } = await client.POST("/api/v1/auth/logout");
    return response.ok || response.status === 401 ? { ok: true, data: true } : { ok: false, problem: problemOf(error) };
  } catch {
    return { ok: false, problem: NETWORK };
  }
};

/** Short, kind messages for the codes the sign-in flow can return (the API's `code` is the i18n key). */
const MESSAGES: Record<string, string> = {
  invalid_phone: "That doesn't look like an Indian mobile number.",
  otp_cooldown: "Please wait a moment before asking for another code.",
  otp_rate_limited: "Too many codes requested. Try again later.",
  otp_invalid: "That code doesn't match.",
  otp_locked: "Too many wrong codes. Ask for a new code.",
  login_rate_limited: "Too many attempts. Please wait a few minutes.",
  too_young: "BALKADU is for children aged 5 and up.",
  is_adult: "This person can create their own account.",
  child_limit_reached: "You can add up to 6 children.",
  consent_notice_invalid: "The consent notice changed. Please review it again.",
  consent_purposes_required: "Learning and parent reports consent are required.",
  followups_not_allowed: "Questions to the AI are for learners aged 13 and over.",
  followups_off: "Your grown-up has turned off questions for now.",
  followup_quota_reached: "You've used today's questions. Back tomorrow.",
  question_required: "Type a question first.",
  personal_data: "Please don't share personal details like phone numbers or addresses.",
  step_out_of_range: "That step isn't part of this journey.",
  children_exist: "Delete your children's profiles first, then you can delete your account.",
  free_text_not_allowed: "Pick a lesson from the list for now.",
  generation_allowance_used: "You've used today's new journeys. Ready lessons are always free.",
  generation_off: "Making new journeys is turned off for this profile. Ready lessons are always free.",
  not_in_library: "There's no lesson on that yet. Try another topic.",
  signup_required: "We don't know this number yet. Start with Get started.",
  under_18: "Ask a parent to set up BALKADU for you.",
  terms_required: "Please accept the Terms and Privacy Notice.",
  account_locked: "This account is locked. Contact support.",
  network_error: "We couldn't reach BALKADU. Check your connection and try again.",
};

export const problemMessage = (p: Problem): string => MESSAGES[p.code] ?? p.detail ?? "Something went wrong. Please try again.";
