import { api, isProblem } from "./client";
import { call, NETWORK, type Outcome } from "./auth";

type Client = typeof api;
export type Language = "en" | "hi" | "mr";
export type AccessMode = "child_mode" | "pin_login" | "teen_login";

export const getConsentNotice = (language: Language, client: Client = api) =>
  call(() => client.GET("/api/v1/consent/notice", { params: { query: { language } } }));

export interface ChildInput {
  displayName: string;
  birthYear: number;
  birthMonth: number;
  preferredLanguage: Language;
  avatarKey: string;
  accessMode: AccessMode;
  noticeId: string;
  /** Purposes the parent agreed to; the two required ones are always sent. */
  shareWithSchool: boolean;
}

export const createChild = (c: ChildInput, client: Client = api) =>
  call(() =>
    client.POST("/api/v1/profiles/children", {
      body: {
        displayName: c.displayName,
        birthYear: c.birthYear,
        birthMonth: c.birthMonth,
        preferredLanguage: c.preferredLanguage,
        avatarKey: c.avatarKey,
        accessMode: c.accessMode,
        consent: {
          noticeId: c.noticeId,
          purposes: c.shareWithSchool
            ? ["learning_service", "parent_reports", "aggregate_improvement"]
            : ["learning_service", "parent_reports"],
          declaration: true,
        },
      },
    }),
  );

/** The parent PIN that gates leaving child mode. 4 to 6 digits. */
export async function setParentPin(pin: string, client: Client = api): Promise<Outcome<true>> {
  try {
    const { error } = await client.PUT("/api/v1/account/pin", { body: { pin } });
    if (error === undefined) return { ok: true, data: true };
    return { ok: false, problem: isProblem(error) ? error : NETWORK };
  } catch {
    return { ok: false, problem: NETWORK };
  }
}

/** Sets the child's own PIN or password; the server picks a username when none is given. */
export const setLearnerCredential = (profileId: string, secret: string, client: Client = api) =>
  call(() =>
    client.PUT("/api/v1/profiles/{profile_id}/credential", { params: { path: { profile_id: profileId } }, body: { secret } }),
  );

export const MODE_FOR = { child: "child_mode", pin: "pin_login", teen: "teen_login" } as const;
export const LANGUAGE_FOR: Record<string, Language> = { English: "en", "हिंदी": "hi", "मराठी": "mr" };
