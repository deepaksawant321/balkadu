# BALKADU · Product Requirements Document (PRD)

| Field | Value |
|---|---|
| Version | 0.1 (draft for founder review) |
| Date | 2026-11-28 |
| Phase | 2: Detailed PRD and user journeys |
| Owner | Founder (product) · drafted by the AI product/engineering team |
| Status | Draft. Coding must not start until this PRD, UX (Phase 3), architecture (Phase 4) and schema (Phase 5) are approved |
| Based on | Phase 1 strategy in [business strategy](../00-business-strategy/BUSINESS_BLUEPRINT.md); decisions D-001 to D-004 in [`DECISION_LOG.md`](../07-execution/DECISION_LOG.md) |

**Legend:** **[A]** assumption, to be validated · **[R]** team recommendation adopted as a requirement · **[Q-n]** open question ([OPEN_QUESTIONS.md](../07-execution/OPEN_QUESTIONS.md)) · **[L]** needs legal confirmation before pilot
**Requirement keywords:** **MUST** = required for release · **SHOULD** = expected unless a good reason is recorded · **MAY** = optional.
**Release tags:** `MVP` · `P2` (Phase 2, months 6–18) · `FUT` (future, 18 months+)

---

## Contents
- [1. Product overview](#1-product-overview)
- [2. Release scope: MVP vs Phase 2 vs Future](#2-release-scope-mvp-vs-phase-2-vs-future)
- [3. User types and permissions](#3-user-types-and-permissions)
- [4. Age-specific experiences](#4-age-specific-experiences)
- [5. User journeys](#5-user-journeys)
- [6. MVP modules](#6-mvp-modules)
- [7. Business rules](#7-business-rules)
- [8. Non-functional requirements](#8-non-functional-requirements)
- [9. Security and privacy requirements](#9-security-and-privacy-requirements)
- [10. Analytics and KPIs](#10-analytics-and-kpis)
- [11. Global error and edge cases](#11-global-error-and-edge-cases)
- [12. Phase 2 features](#12-phase-2-features)
- [13. Future features](#13-future-features)
- [14. Assumptions, open questions, dependencies](#14-assumptions-open-questions-dependencies)
- [15. Glossary](#15-glossary)

## 1. Product overview

### 1.1 Vision
**Learn Anything. Discover Everything. Grow Every Day.**

### 1.2 Product summary
BALKADU is an AI learning companion for all ages (D-001) in English, Hindi and Marathi. It turns any topic into a structured **learning journey** (Discover → Understand → Visualise → Practise → Create → Evaluate → Recommend), checks real understanding through **activities**, records **mastery**, rewards learning (not screen time), and gives **parents** (and pilot teachers) honest visibility. It is safe for children by design and compliant with India's DPDP Act 2023 and Rules 2025.

### 1.3 MVP goals (from D-004 and Phase 1 §06)
| ID | Goal | Measure (target) |
|---|---|---|
| G1 | Learners achieve measurable learning | Pre/post mastery gain ≥ 15 percentage points on the pilot syllabus |
| G2 | Learners return without screen-time tricks | D7 ≥ 30%, D30 ≥ 15% |
| G3 | Parents and schools trust BALKADU | Parent report open rate ≥ 50%; ≥ 2 school pilots; ≥ 1 converts to paid |
| G4 | AI is affordable | AI cost < ₹15 per active learner per month |
| G5 | Safety | 0 critical safety incidents reaching a child; sampled content error rate < 1% |

### 1.4 Non-goals for the MVP
Open-ended chatbot; short-video feed/reels; social features between learners; exam-coaching courses; teacher dashboard (pilot uses manual reports); in-app payments; native mobile apps; drawing, speaking, coding and simulation activities.

### 1.5 Anti-goals (failure even if it "works")
- Learners spend more time but don't master more skills.
- Any child's data is used for advertising or for model training by default.
- Wrong AI-generated answers are used to score a child.
- Adults and children can contact each other.
- BALKADU looks like a kids-only app to adults (D-001's reason).

### 1.6 Pilot context (D-003)
- Geography: Maharashtra (Pune/Mumbai metro + one tier-2 city); available India-wide.
- Pilot syllabus: Maths + Science, Classes 4–9, CBSE and Maharashtra State Board (SSC) overlap **[Q-16]**.
- Open topics: "Learn any topic" journeys generated within age-safety rules.
- Content languages: English and Marathi are human-reviewed for the pilot syllabus; Hindi is AI-generated with a lighter review **[R]**. UI is in all three languages.

---

## 2. Release scope: MVP vs Phase 2 vs Future

| Area | MVP | Phase 2 (P2) | Future (FUT) |
|---|---|---|---|
| Accounts | Adult and parent signup (phone OTP / email), child and teen profiles, consent, deletion, export | School-provisioned accounts, Google sign-in for adults, multiple guardians per child | School SSO, APAAR/school ID integration **[Q-9]** |
| Learning Studio | Journeys (library-first + generated), follow-ups within allowance, diagrams, 3 languages | Voice input/output, multi-week courses, photo-of-textbook questions (13+), more languages | Multimodal tutor, AR/visual simulations |
| Activities | MCQ, matching, fill-in-the-blank, flashcards, explain-it-back (13+) | Drawing, speaking, puzzles, coding (13+) | Simulations, collaborative projects |
| Intelligence | Skill map (pilot syllabus), evidence log, mastery score, rule-based recommendations | Knowledge graph (pgvector), spaced repetition, difficulty calibration | Proprietary sequence models from consented, de-identified aggregate data |
| Rewards | XP, levels, badges, weekly goals | Certificates, family challenges, class goals | Physical kits / sponsored challenges (untargeted) |
| Dashboards | Learner view, parent view, weekly email report | Teacher and class dashboard, school admin, WhatsApp reports **[Q-10]** | District/CSR programme dashboards |
| Parent controls | Consent, AI allowance, time limits, topic restrictions, conversation visibility, report, delete | Schedules (school-night limits), multiple children comparison off by default | — |
| Schools | Manual pilot: class code + weekly report export (CSV/PDF) by admin | Teacher product, assignments, school billing | Integrations, marketplace for schools |
| Monetisation | Free tier + quotas; pre-order link for willingness-to-pay test (outside the app) | Family Plus, AI credit packs, topic packs, certificates, school licences **[Q-3]** | Creator marketplace, CSR programmes, sponsored untargeted challenges |
| Platforms | Responsive web/PWA (Android Chrome first) | Flutter Android app | iOS, global markets |
| Content ops | Admin console: review queue, content edit, safety reports, user support | Reviewer marketplace / contractor workflows | Creator studio |
| Future modules | — | — | Educational reels, learner news, creator ecosystem, marketplace |

---

## 3. User types and permissions

### 3.1 User types

| ID | User type | Description | Age | Release |
|---|---|---|---|---|
| U1 | **Guest** | Visitor not signed in; can browse the landing page, sample journeys (read-only) and the privacy policy | Any | MVP |
| U2 | **Adult Learner** | Self-registered learner aged 18+ | 18+ | MVP |
| U3 | **Parent / Guardian** | Adult (18+) who manages one or more child profiles and gives consent. Every parent also has their own Adult Learner profile (family as the unit) | 18+ | MVP |
| U4 | **Little Learner** | Child profile, 5–8, used on a parent's device in child mode | 5–8 | MVP |
| U5 | **Explorer** | Child profile, 9–12, used in child mode or with a parent-issued login | 9–12 | MVP |
| U6 | **Achiever (Teen)** | Teen profile, 13–17, with own login linked to a consenting parent | 13–17 | MVP |
| U7 | **Pilot Teacher** | Teacher at a pilot school; holds a class code; receives weekly class reports (no dashboard in MVP) | 18+ | MVP (lite) |
| U8 | **Content Reviewer** | Internal or contracted subject/language expert who reviews AI-generated content | 18+ | MVP |
| U9 | **Safety & Support Moderator** | Internal staff handling safety reports, user support, consent issues | 18+ | MVP |
| U10 | **Super Admin** | Founder/ops: configuration, quotas, roles, audit | 18+ | MVP |
| U11 | **School Admin** | Manages school accounts, classes, teachers, billing | 18+ | P2 |
| U12 | **Creator** | Verified teacher-creator publishing journeys | 18+ | FUT |

Under-5s are **not** supported (Phase 1 recommendation, adopted). The age gate MUST stop under-5 profile creation.

### 3.2 Permission matrix (MVP)

Legend: ✅ allowed · ⚙️ allowed within parent-set limits · 👁 view only · ❌ not allowed · — not applicable

| Capability | Guest | Adult | Parent | Little 5–8 | Explorer 9–12 | Teen 13–17 | Pilot Teacher | Reviewer | Moderator | Super Admin |
|---|---|---|---|---|---|---|---|---|---|---|
| Browse landing page & sample journeys | ✅ | ✅ | ✅ | — | — | — | ✅ | — | — | — |
| Create own account | ✅ (18+ only) | — | — | ❌ | ❌ | ❌ (parent creates) | ✅ | invited | invited | invited |
| Create / edit child & teen profiles | ❌ | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| Give / withdraw parental consent | ❌ | ❌ | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | 👁 (records) | 👁 |
| Start curated catalogue journeys | 👁 sample | ✅ | ✅ | ⚙️ | ⚙️ | ⚙️ | ✅ (preview) | ✅ | ✅ | ✅ |
| Request a new "any topic" journey (AI generation) | ❌ | ✅ | ✅ | ❌ | ❌ (D-012) | ⚙️ | ✅ | ✅ | ❌ | ✅ |
| Free-text follow-up questions to AI | ❌ | ✅ | ✅ | ❌ | ❌ (D-012) | ⚙️ | ✅ | ✅ | ❌ | ✅ |
| Do activities & earn XP | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| View own progress | — | ✅ | ✅ | ✅ (simplified) | ✅ | ✅ | — | — | — | — |
| View a child's progress & AI conversations | ❌ | ❌ | ✅ (own children) | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ (on safety case) | ✅ (audited) |
| Set AI allowance, time limits, topic restrictions | ❌ | — | ✅ (own children) | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ (global caps) |
| Join a pilot class with class code | ❌ | ❌ | ✅ (on behalf of child) | ❌ | ❌ | ✅ (with parent consent on file) | ❌ | ❌ | ❌ | ✅ |
| Receive class weekly report | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ (own class, aggregated + per student first name) | ❌ | ❌ | ✅ |
| Report content / safety issue | ✅ | ✅ | ✅ | ✅ (simple "tell a grown-up" button) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Review / edit / publish content | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ | ❌ | ✅ |
| Handle safety reports, suspend accounts | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ | ✅ |
| Configure quotas, models, policies, roles | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |
| Export / delete own data | — | ✅ | ✅ (incl. children) | ❌ | ❌ | request via parent | ✅ (own) | — | — | — |

**Permission rules:**
- PERM-1: Child and teen profiles MUST always belong to exactly one consenting Parent in the MVP (multiple guardians: P2).
- PERM-2: Staff access to a learner's content or AI conversations MUST be logged in the audit log with reason code. Moderators may access only within an open safety case.
- PERM-3: Pilot Teachers MUST NOT see AI conversation text, only progress aggregates and per-student mastery summaries (first name + last initial).
- PERM-4: Roles U8–U10 MUST use two-factor authentication.
- PERM-5: A teen MUST NOT be able to unlink themselves from a parent, change their age band, or raise their own limits.

---

## 4. Age-specific experiences

### 4.1 Experience matrix

| Dimension | Little Learners 5–8 | Explorers 9–12 | Achievers 13–17 | Adults 18+ |
|---|---|---|---|---|
| Access | Child mode on parent's device; profile picker; exiting child mode needs the parent PIN | Child mode, or a parent-issued login (username + 6-digit PIN) | Own login (username/phone + password), linked to parent | Own account |
| Visual style | Playful, large touch targets (≥ 48px), illustrations, mascot guide | Playful-modern, progress maps | Clean, modern, minimal mascot | Clean, professional; no mascot by default |
| Reading load | Minimal text; audio narration of every step (TTS) **[R]** | Short sentences, optional narration | Standard | Standard |
| Content source | **Curated, human-reviewed catalogue only** | **Curated, human-reviewed catalogue only** (D-012); a topic not in the catalogue is queued for review | Catalogue + "any topic" generation | Catalogue + "any topic" generation |
| Free-text AI | ❌ none (tap choices only) | ❌ none in the MVP (D-012); may return later as follow-ups that quote only the reviewed journey text | Follow-ups inside a journey; within allowance | Follow-ups; within allowance |
| Default daily AI follow-ups **[A]** | 0 | 0 (off, D-012) | 5 (parent can set 0–15) | 5 free |
| Default new generated journeys/day **[A]** | 0 | 0 (off, D-012) | 3 | 3 |
| Activities | Tap-MCQ (pictures), matching, flashcards | MCQ, matching, fill-in, flashcards | All 5 incl. explain-it-back | All 5 incl. explain-it-back |
| Session time default **[A]** | 30 min/day (parent adjustable 10–90) | 60 min/day (adjustable 15–180) | No default limit (parent may set) | None |
| Rewards | Stars + stickers (badges), level-up animation; no streak-loss messaging | XP, levels, badges, weekly goal; gentle streak (no loss shaming) | XP, levels, badges, weekly goal, optional streak | XP, levels, badges, optional streak; can hide gamification |
| Recommendations | "Next adventure" picked from catalogue | Next skill + 1 curiosity topic | Next skill + gaps + curiosity | Next in journey + related topics |
| Parent visibility | Full: activity, progress, conversations (none exist) | Full (no AI conversations exist in the MVP) | Progress + topics by default; conversation text visible only if parent enables "conversation review" with notice shown to teen **[R][L]** | — |
| Safety policy tier | Strictest (T1) | Strict (T2) | Standard-minor (T3) | Adult (T4) |
| Images | Pre-approved illustrations & diagram templates only | Same | Diagrams; no AI image generation | Diagrams; no AI image generation in MVP |
| External links | None | None | Curated links only (allow-list) | Curated links (allow-list) |

### 4.2 Safety policy tiers (applied by the AI gateway and moderation)

| Tier | Blocked topics (examples, full list in Phase 6) | On a blocked request |
|---|---|---|
| T1 (5–8) | All non-catalogue requests (no free text exists) | — |
| T2 (9–12) | Sexual content, violence detail, self-harm methods, drugs/alcohol, weapons, dating, gambling, extremism, personal-data requests, medical/legal advice beyond basic science | Friendly redirect ("Let's ask a grown-up about that"), parent notified in weekly report; self-harm signals trigger the safety protocol (§6.7) |
| T3 (13–17) | Sexual content, self-harm methods, illegal activity how-to, extremism, gambling, personal data | Neutral refusal + suggestion of suitable topics; self-harm signals trigger the safety protocol (helpline info) |
| T4 (18+) | Illegal activity how-to, sexual content, hate, self-harm methods | Neutral refusal; safety protocol for self-harm signals |

Health, sexuality-education and puberty topics for 9–17 SHOULD be served only from reviewed catalogue content aligned with school curricula **[R]**.

---

## 5. User journeys

Moved to [USER_JOURNEYS.md](USER_JOURNEYS.md) (J1–J12).

---

## 6. MVP modules

Module IDs follow [MODULE_CATALOGUE.md](MODULE_CATALOGUE.md). User stories use **"As a … I want … so that …"**. Acceptance criteria use **Given / When / Then**. Every story is `MVP` unless tagged.

---

### 6.1 M1 · Authentication & Learner Profiles

**Purpose:** Secure accounts, the family structure, age bands, language and consent.

#### Functional requirements
| ID | Requirement | Priority |
|---|---|---|
| FR-M1-01 | The system MUST let adults (18+) register with phone OTP (Indian +91 numbers in the MVP) or email magic link. | MUST |
| FR-M1-02 | The system MUST present a neutral age gate (birth year, then month if the band is borderline) before collecting any other personal data. The age gate MUST NOT hint at the "right" answer. | MUST |
| FR-M1-03 | If the age-gate result is < 18, the system MUST NOT create an account; it MUST show a parent-invite path. | MUST |
| FR-M1-04 | A Parent MUST be able to create up to **6** child/teen profiles **[A]**. | MUST |
| FR-M1-05 | Child profile fields: display name (nickname allowed, 2–20 chars), birth year + month, preferred language, optional school name and class, avatar from a preset list. No photo upload, no surname required. | MUST |
| FR-M1-06 | The system MUST derive the age band from birth year/month and re-evaluate it on each login; band changes (e.g. turning 9) MUST upgrade the experience automatically and notify the parent. Turning 18 → see BR-ACC-5. | MUST |
| FR-M1-07 | The system MUST block profiles for children under 5. | MUST |
| FR-M1-08 | The system MUST obtain **verifiable parental consent** before any processing of a child's personal data beyond what is needed to obtain consent. The verification mechanism MUST be pluggable (consent-provider interface) and MUST be approved by legal counsel before the pilot **[L][Q-6]**. Candidate mechanisms: (a) the parent's identity/age confirmed via a DigiLocker-based or other authorised age token; (b) the parent is a verified adult account holder (OTP + declaration), if counsel confirms that it suffices. | MUST |
| FR-M1-09 | Consent records MUST store: parent ID, child profile ID, notice version, language, purposes consented, method, timestamp, IP/device hash, and withdrawal timestamp. Records are immutable (append-only). | MUST |
| FR-M1-10 | Child access modes: **child mode** (5–12) on the parent's device with a profile picker and a parent PIN (4–6 digits) to exit; **PIN login** for 9–12 (username + 6-digit PIN); **teen login** for 13–17 (username + password ≥ 8 chars). | MUST |
| FR-M1-11 | Usernames for children MUST be system-suggested (e.g. "BlueTiger482") and MUST NOT contain the child's real name, phone or email (validated). | MUST |
| FR-M1-12 | Sessions: adults/parents 30 days rolling with refresh; teens 14 days; child-mode sessions end when the parent PIN is required or the time budget ends. | MUST |
| FR-M1-13 | Users MUST be able to change language at any time; the UI updates immediately; existing journeys stay in their original language, with an option to "open in another language" (served from the library if available, otherwise generated). | MUST |
| FR-M1-14 | Parents and adults MUST be able to export and delete data (see J10, §9). | MUST |
| FR-M1-15 | Account recovery: phone OTP or email; teen password reset via the parent account. | MUST |
| FR-M1-16 | Pilot class join via class code (8 characters, expiring, rate-limited), with explicit parent consent to share progress summaries with the school. | MUST |
| FR-M1-17 | Google sign-in for adults; multiple guardians per child; transfer of child profiles between guardians. | P2 |

#### User stories and acceptance criteria
**US-M1-01 · Adult signup.** As an adult learner, I want to sign up with my phone number so that I can start learning quickly.
- AC1: Given I enter a valid +91 number, when I request an OTP, then a 6-digit OTP valid for 5 minutes is sent and "Resend" is disabled for 30 seconds.
- AC2: Given I enter the correct OTP within 5 minutes, when I submit, then my account is created and I reach onboarding.
- AC3: Given I enter a wrong OTP 5 times, then OTP entry is locked for 15 minutes for that number, with a clear message.
- AC4: Given I have not accepted the Terms and Privacy Notice, then I cannot proceed.

**US-M1-02 · Neutral age gate.** As BALKADU, I want to determine age without nudging so that children aren't signed up as adults.
- AC1: Given I am a guest starting signup, then I am asked for my birth year from a full list with no preselected value.
- AC2: Given my selection makes me < 18, then no account is created and I see "Ask a parent to set up BALKADU for you" with a shareable invite link.
- AC3: Given the age gate was failed on a device, when the same device retries within 24 hours, then the parent path is shown again (device-local flag) **[R]**.

**US-M1-03 · Parent creates a child profile with consent.** As a parent, I want to create a profile for my child and give consent so that my child can learn safely.
- AC1: Given I am a verified adult, when I choose "Add a child", then I see the consent notice in my language before any child data fields.
- AC2: Given I complete the approved verification and consent, when I submit nickname and birth year/month, then the profile is created with the correct band and band-default controls.
- AC3: Given the birth date computes to under 5, then creation is blocked with an explanation.
- AC4: Given verification fails or is abandoned, then the profile shows "Consent pending", the child cannot start any activity, and it auto-deletes after 7 days if still pending **[A]**.
- AC5: Given a consent record is created, then it contains all fields in FR-M1-09 and cannot be edited, only superseded or withdrawn.

**US-M1-04 · Child mode.** As a parent of a 6-year-old, I want a locked child mode so that my child stays in their own learning space.
- AC1: Given I select my child's avatar, then all parent/adult navigation is hidden.
- AC2: Given my child tries to exit or switch profiles, then the parent PIN is required.
- AC3: Given the PIN is entered wrong 5 times, then PIN entry locks for 10 minutes and the parent is notified.

**US-M1-05 · Teen login.** As a teen, I want my own login so that I can learn on my own device.
- AC1: Given my parent created my credentials, when I log in the first time, then I must set a new password (≥ 8 chars, not my username).
- AC2: Given I am logged in, then I cannot change my birth date, unlink from my parent, or raise limits.
- AC3: Given I am logged in, then a transparency panel shows exactly what my parent can see.

**US-M1-06 · Join a pilot class.** As a parent, I want to add my child to their school's class so that the teacher sees progress.
- AC1: Given a valid, unexpired class code, then I see the school and class name and a consent toggle for sharing progress summaries.
- AC2: Given I consent, then my child appears in the class roster as first name + last initial only.
- AC3: Given 5 invalid codes in 10 minutes from one account, then code entry locks for 30 minutes.

#### Edge cases
| Case | Expected behaviour |
|---|---|
| Parent enters a child birth date making them 18+ | Blocked: "This person can create their own account." |
| Child turns 13 during use | Band switches to Teen at next login; parent notified; teen login creation prompted (child mode remains usable until set). |
| Child turns 18 | BR-ACC-5: the parent is notified 30 days ahead; at 18 the profile converts to an independent adult account only after the young adult verifies their own phone/email and accepts terms; parent visibility ends. |
| The same phone number used by two parents | Not allowed in the MVP (one phone = one account). Second guardian: P2. |
| Parent forgets the child-mode PIN | Reset via OTP to the parent's phone. |
| Duplicate child profiles (same name + birth date) | Warn; allow if confirmed (twins). |
| Shared family device, multiple adults | Each adult signs in separately; child mode is available from the parent account that owns the child. |
| OTP SMS delivery failure | Retry; offer email; log delivery failures for vendor monitoring. |

---

### 6.2 M2 · AI Learning Studio

**Purpose:** Turn any topic into a structured, levelled, validated learning journey: **journeys, not chat** (D-004).

#### Journey structure (canonical content model; detailed schema in Phases 5–6)
A **Journey** has: topic, subject, skill IDs, age band, language, difficulty (1–5), source (`library-reviewed`, `library-auto`, `generated-live`), validation status, content version and ordered **steps**:
1. **Hook / Discover**: 1–2 sentences connecting to the learner's world.
2. **Understand**: 2–5 explanation cards (≤ 60 words each for 5–8, ≤ 120 for 9–12, ≤ 180 for 13+), with local examples.
3. **Visualise**: 1–2 diagram specs rendered from templates (number line, bar model, labelled diagram, flowchart, timeline, comparison table).
4. **Practise**: 4–10 activity items (M3) with answer keys and hints.
5. **Create**: explain-it-back prompt (13+ and adults in the MVP).
6. **Evaluate**: summary of results and mastery change.
7. **Recommend**: 1–3 next journeys or reviews.

#### Functional requirements
| ID | Requirement | Priority |
|---|---|---|
| FR-M2-01 | Learners MUST be able to discover journeys via (a) a curated catalogue by subject/class/interest, (b) search, (c) recommendations, and (d) a "Learn anything" box (bands allowed per §3.2). | MUST |
| FR-M2-02 | Every request MUST pass topic classification and the safety policy for the learner's tier before retrieval or generation. | MUST |
| FR-M2-03 | **Library-first:** the system MUST search the library for a matching journey (same topic/skill, band, language, compatible difficulty) and serve it if found above the similarity threshold **[A: threshold set in Phase 6]**. | MUST |
| FR-M2-04 | If no match exists and the learner may generate, the system MUST generate a journey via the AI gateway as structured JSON conforming to the journey schema, run automated validation (P2), then serve it. | MUST |
| FR-M2-05 | Generated journeys that pass automated validation MUST be stored as `library-auto` for reuse, and MUST enter the human review queue if requested ≥ 3 times or if they belong to the pilot syllabus. | MUST |
| FR-M2-06 | Generation SHOULD stream so the first Understand card appears quickly (§8). | SHOULD |
| FR-M2-07 | Journeys MUST adapt reading level, examples and length to the band and the learner's current mastery (difficulty 1–5). | MUST |
| FR-M2-08 | Journeys MUST be produced in the learner's language; Marathi and Hindi MUST use natural, age-appropriate Devanagari; numerals follow the user setting (Western digits by default) **[A]**. | MUST |
| FR-M2-09 | Follow-up questions MUST be scoped to the current journey; the AI receives the journey context and MUST redirect off-topic requests. | MUST |
| FR-M2-10 | Each follow-up MUST consume 1 unit of the daily allowance (P5); the remaining count MUST be visible. | MUST |
| FR-M2-11 | Follow-up answers MUST pass output moderation before display. Under-13s have no follow-ups in the MVP (D-012); if they return, answers MUST be grounded in the reviewed journey text and visible to the parent. | MUST |
| FR-M2-12 | All AI-generated content MUST be labelled ("Made with AI · reviewed" or "Made with AI"). | MUST |
| FR-M2-13 | Learners MUST be able to pause and resume a journey at the exact step/item, across devices. | MUST |
| FR-M2-14 | Learners MUST be able to rate a journey (helpful / not helpful + reason) and report problems (J9). | MUST |
| FR-M2-15 | Diagrams MUST render from a structured spec using approved templates; no free-form AI image generation in the MVP. | MUST |
| FR-M2-16 | Audio narration (TTS) MUST be available for 5–8 and SHOULD be available for all bands in EN/HI/MR **[A: verify Marathi TTS quality]**. | MUST (5–8) |
| FR-M2-17 | Voice input, photo questions (13+), multi-week courses. | P2 |

#### User stories and acceptance criteria
**US-M2-01 · Learn any topic.** As an adult learner, I want to type any topic and get a structured lesson so that I understand it, not just read an answer.
- AC1: Given an allowed topic with a library journey, then it opens within the library-serve latency target (§8).
- AC2: Given no library journey, then one is generated, validated and its first card shown within the generation latency target, labelled "Made with AI".
- AC3: Given generation or validation fails twice, then I see "We couldn't build a reliable lesson on this yet" plus up to 3 related catalogue journeys, and my generation allowance is **not** consumed.
- AC4: Given the topic is blocked for my tier, then I see a neutral refusal with suggested topics and nothing is generated.

**US-M2-02 · Age-appropriate explanation.** As a 10-year-old, I want examples I know so that I understand easily.
- AC1: Given band 9–12 and language Marathi, then all cards are in Marathi, each ≤ 120 words, with ≥ 1 everyday local example per journey.
- AC2: Given my mastery on the skill is < 40, then the journey difficulty is ≤ 2.

**US-M2-03 · Follow-up within a journey.** As a teen, I want to ask about the step I'm on so that I can clear my doubt.
- AC1: Given remaining allowance and an on-topic question, then I get a moderated answer ≤ 150 words in my language and my allowance decreases by 1.
- AC2: Given an off-topic request (e.g. "write my essay"), then I'm redirected to start a new journey (if allowed) and no allowance is consumed **[R]**.
- AC3: Given my allowance is 0, then the input is disabled with the reset time ("Resets at midnight IST").
- AC4: Given my question contains personal data, then it is blocked before reaching the AI provider, with a privacy reminder.

**US-M2-04 · Resume.** As a learner, I want to continue where I left off.
- AC1: Given I left at Practise item 3, then "Continue" on any device opens item 3 with earlier answers preserved.

**US-M2-05 · Little Learner adventure.** As a 6-year-old, I want to tap pictures and hear the story so that I can learn without reading much.
- AC1: Given child mode, then each card auto-plays narration once (replay available) and no free-text input exists.
- AC2: Given band 5–8, then only `library-reviewed` content is served.

#### Edge cases
| Case | Expected behaviour |
|---|---|
| Ambiguous topic ("Java") | One tap-choice clarification (programming language / island / coffee) before generating. |
| Very broad topic ("Physics") | Offer 3–5 narrower starter journeys instead of one huge journey. |
| Homework-copy intent ("solve this for me") | Guided mode: hints and method first, not the bare final answer **[R]**. |
| Mixed-language input (Hinglish, Marathi in Latin script) | Detect intent; respond in the profile language; MAY offer a language switch. |
| Contested topics or current events | Minors: reviewed content only, otherwise refuse generation; adults: neutral, sourced summary. |
| AI provider timeout or outage | Retry once with backoff, then the fallback model (P1), then library alternatives; no allowance consumed. |
| Generated JSON invalid | One auto-repair attempt, then one regeneration, then graceful failure (US-M2-01 AC3). |
| Library journey unpublished mid-journey | "This lesson is being improved"; progress saved; alternative offered. |
| Language not in library | Generate in that language; if Marathi/Hindi validation confidence is low, offer English with a note. |
| Repeated blocked requests (minor) | After 3 in 24h, flagged in the parent report; self-harm topics follow the safety protocol (FR-M7-05). |

---

### 6.3 M3 · Activity Engine

**Purpose:** Practise, create and evaluate with **validated** answer keys.

| Activity type | Bands | Scoring | Notes |
|---|---|---|---|
| MCQ (single answer; 2–4 options; picture options for 5–8) | All | Auto | Plausible distractors; no "all of the above" for 5–8 |
| Matching (2–6 pairs; drag or tap-pair) | All | Auto | Tap alternative to drag |
| Fill-in-the-blank (text/numeric) | 9+ | Auto with normalisation (case, whitespace, Devanagari/Western digits, units, specified equivalents) | Accepted-answer list + numeric tolerance |
| Flashcards (self-rated) | All | Self-rated; never mastery evidence on its own | Feeds spaced review in P2 |
| Explain-it-back (20–300 chars) | 13+, adults | AI rubric grading 0–3 with feedback | Evidence only above the confidence threshold |

#### Functional requirements
| ID | Requirement | Priority |
|---|---|---|
| FR-M3-01 | Every scored item MUST have an answer key with status `verified` (rule-checked, AI-verifier-agreed, or human-reviewed). Other items are shown as "Practice (unscored)" and MUST NOT affect mastery or XP (BR-CNT-3). | MUST |
| FR-M3-02 | Each item MUST support up to 2 progressive hints and a worked explanation after the final attempt. | MUST |
| FR-M3-03 | Up to 2 attempts per item; evidence records first-attempt correctness, attempts, hints used and time taken. | MUST |
| FR-M3-04 | Answer normalisation MUST handle Devanagari digits, common units and whitespace; numeric answers support a defined tolerance. | MUST |
| FR-M3-05 | Explain-it-back MUST be graded against a rubric (key-idea list) and return feedback ≤ 80 words; low confidence means feedback only, no mastery update. | MUST |
| FR-M3-06 | All activities MUST be keyboard- and screen-reader-operable. | MUST |
| FR-M3-07 | Activities MUST work offline for downloaded library journeys; attempts sync idempotently. | MUST |
| FR-M3-08 | Learners MUST be able to report "I think this answer is wrong", creating a content case. | MUST |
| FR-M3-09 | Drawing, speaking, puzzles, coding (13+). | P2 |
| FR-M3-10 | Simulations, collaborative activities. | FUT |

#### User stories and acceptance criteria
**US-M3-01 · Hints.** As an Explorer, I want hints when stuck so that I can solve it myself.
- AC1: Given a wrong first attempt, then I see "Try again" and a Hint button.
- AC2: Given I use hint 1 and answer correctly on attempt 2, then evidence records `correct=true, first_attempt=false, hints=1`.
- AC3: Given a wrong second attempt, then the correct answer and worked explanation are shown.

**US-M3-02 · Unverified items never score.** As a parent, I want my child scored only on verified answers.
- AC1: Given an item's key is not `verified`, then it shows a "Practice" label and produces no XP or mastery change.

**US-M3-03 · Explain it back.** As a teen, I want feedback on my own explanation.
- AC1: Given 20–300 characters submitted, then I see a 0–3 score, what I got right and one improvement within the grading latency target.
- AC2: Given low grading confidence, then feedback is marked "Practice feedback" with no mastery change.
- AC3: Given personal data or abuse in the text, then it is blocked/moderated before grading.

**US-M3-04 · Report a wrong answer.** As a learner, I want to report an answer I think is wrong.
- AC1: Given I report an item, then a content case is created (item ID + my answer) and the item is excluded from my mastery until resolved.

#### Edge cases
| Case | Expected behaviour |
|---|---|
| Several correct answers for a fill-in | Accepted-answers list; reports trigger re-review. |
| Rapid guessing (< 1s per answer, repeatedly) | Lower evidence weight; no XP for items answered in < 1s **[A]** (BR-RWD-3). |
| Duplicate submission after reconnect | Idempotency key per attempt; counted once. |
| Item later found wrong | Unpublish; recompute mastery and XP silently (no visible negative XP for children). |
| Long matching on small screens | Max 4 pairs per screen for 5–8 and ≤ 360px widths. |

---

### 6.4 M4 · Learning Intelligence (v0)

**Purpose:** Know what the learner knows and decide what's next, using educational evidence only.

| ID | Requirement | Priority |
|---|---|---|
| FR-M4-01 | The system MUST maintain a **skill map** for the pilot syllabus: subject → chapter → skill, with prerequisites, class level and board tags (CBSE, MH-SSC). | MUST |
| FR-M4-02 | Open-topic journeys MUST be tagged to a generic topic node and produce "explored topics"; they produce mastery only when mapped to a skill **[R]**. | MUST |
| FR-M4-03 | Every scored attempt MUST create an **evidence record** (learner, skill, item, correctness, attempts, hints, time, timestamp, content version). | MUST |
| FR-M4-04 | The system MUST compute a **mastery score (0–100)** per learner per skill with a transparent model (Elo- or BKT-style; chosen in Phase 6). | MUST |
| FR-M4-05 | Mastery states: `not started`; `learning` (< 50); `practising` (50–79); `mastered` (≥ 80 **and** evidence from ≥ 2 sessions on different days); `fading` (mastered, no evidence for 21 days, decayed estimate < 80) **[A]**. | MUST |
| FR-M4-06 | Rule-based recommendations: (1) continue an unfinished journey, (2) review fading skills, (3) practise learning/practising skills, (4) next skill whose prerequisites are mastered, (5) one curiosity topic from interests; max 5 on home. | MUST |
| FR-M4-07 | Recommendations MUST respect parent topic restrictions and the band. | MUST |
| FR-M4-08 | Learners and parents SHOULD see why something is recommended ("Because you're practising fractions"). | SHOULD |
| FR-M4-09 | Pilot learners MUST be offered a 10-item diagnostic per pilot chapter at start and after 2 weeks (measures G1). | MUST (pilot) |
| FR-M4-10 | Evidence and mastery MUST be used only for the learner's own learning, parent/teacher reports and de-identified aggregate quality improvement; never for advertising or unrelated profiling **[L][Q-8]**. | MUST |
| FR-M4-11 | Knowledge graph across subjects, spaced repetition, difficulty calibration. | P2 |

**US-M4-01 · See my skills.** As an Explorer, I want to see skills I've mastered so that I feel progress.
- AC1: Given I open "My skills", then each touched skill shows its state and a simple bar; unmastered skills show a next step.

**US-M4-02 · Mastery needs spaced evidence.** As a parent, I want "mastered" to mean real mastery.
- AC1: Given all items correct in one session, then the skill is `practising` until evidence on a second day confirms ≥ 80.

**US-M4-03 · Recommendations respect restrictions.** As a parent who blocked a topic category, I want it never suggested.
- AC1: Given a blocked category, then no recommendation, search result or catalogue tile in it is shown to my child.

| Edge case | Expected behaviour |
|---|---|
| Skill with no reviewed items | Not recommended for mastery; open journeys still possible. |
| Learner switches language | Mastery is language-independent (shared skill IDs). |
| Content version changes | Evidence keeps its version; recompute if an item is invalidated. |
| Deliberate wrong answers to get easier content | Allowed; difficulty adapts; no penalty. |

---

### 6.5 M5 · Reward Engine

**Purpose:** Motivate effort and mastery, never screen time.

| ID | Requirement | Priority |
|---|---|---|
| FR-M5-01 | XP only for learning events: journey completed +20; scored item correct first try +5, second try +2; explain-it-back score ≥ 2 +10; skill mastered +50; fading-skill review completed +15 **[A: tune in pilot]**. | MUST |
| FR-M5-02 | No XP for time spent, logins or unscored items. Daily XP cap 300 **[A]**. | MUST |
| FR-M5-03 | Levels follow a published curve (Level n needs 100 × n XP more than level n-1) **[A]**; band-appropriate celebration. | MUST |
| FR-M5-04 | ~15 badges for learning milestones (first journey, 5 skills mastered, curious explorer across 5 subjects, comeback reviewer, explain-it pro, language explorer…). No streak-length badges > 7 days for under-13s **[R]**. | MUST |
| FR-M5-05 | Weekly goal (default 3 journeys/week, band-adjusted), editable by the learner or parent; a missed goal shows encouragement, never loss messaging. | MUST |
| FR-M5-06 | Streaks optional for 13+ and adults, off for under-13s **[R]**; one automatic freeze per week. | SHOULD |
| FR-M5-07 | No leaderboards or learner comparisons in the MVP. | MUST |
| FR-M5-08 | Adults MAY hide gamification. | SHOULD |
| FR-M5-09 | Certificates, family challenges, class goals. | P2 |

**US-M5-01 · Earn XP for learning.**
- AC1: Given I complete a journey with ≥ 1 scored item attempted, then +20 XP and level progress update.
- AC2: Given I open the app and do nothing, then no XP is awarded.
- AC3: Given I've earned 300 XP today, then further events award 0 XP with "Daily XP max reached, keep learning!" (mastery still updates).

**US-M5-02 · Milestone badges.**
- AC1: Given I master my 5th skill, then "Skill Builder" is awarded once with an animation, and it appears in my parent's weekly report.

| Edge case | Expected behaviour |
|---|---|
| XP item later invalidated | XP silently recalculated; level never visibly drops for under-13s (level floor) **[R]**. |
| Offline completion synced later | XP dated by the original attempt time; cap uses the original date. |
| Device clock manipulation | Server time is authoritative. |

---

### 6.6 M6 · Learning Dashboard

| ID | Requirement | Priority |
|---|---|---|
| FR-M6-01 | **Learner dashboard:** level/XP, weekly goal, skills by state, recent journeys, badges, explored topics; picture version for 5–8. | MUST |
| FR-M6-02 | **Parent dashboard** per child: skills mastered/in progress (week and overall), journeys completed, daily time (7 days), topics explored, AI follow-ups used, safety flags, controls shortcut. | MUST |
| FR-M6-03 | 9–12: the parent can read follow-up questions and answers. 13–17: topics and progress; conversation text only with "conversation review" on (the teen is notified) **[L]**. | MUST |
| FR-M6-04 | **Weekly parent email** every Sunday 6 pm IST **[A]**, in the parent's language: highlights, "where they're stuck", one offline encouragement idea, dashboard link; opt-out available. | MUST |
| FR-M6-05 | **Pilot class report** (CSV + PDF) generated weekly by Super Admin: per student (first name + last initial) mastery on assigned chapters, journeys completed, active days; class aggregates; no conversation text. | MUST (pilot) |
| FR-M6-06 | No sibling or classmate comparisons in the MVP. | MUST |
| FR-M6-07 | Teacher and school dashboards; WhatsApp reports **[Q-10]**. | P2 |

**US-M6-01 · Weekly parent report.**
- AC1: Given my child was active this week, then on Sunday 6 pm IST I receive an email in my language with skills mastered, journeys, total time, topics and safety flags.
- AC2: Given no activity, then the report says so kindly and suggests one starter journey (no guilt framing).
- AC3: Given I unsubscribe, then no further reports are sent and the dashboard remains available.

**US-M6-02 · Where my child is stuck.**
- AC1: Given a skill with ≥ 3 sessions and mastery < 50, then it appears under "Needs help" with a suggested journey.

| Edge case | Expected behaviour |
|---|---|
| No activity yet | Empty states with first-step guidance. |
| 4+ children | Child switcher; one report section per child. |
| Email bounces | Marked undeliverable; in-app banner to update the email. |
| Time zone | IST for all schedules in the MVP. |

---

### 6.7 M7 · Parent Controls & Child Safety

| ID | Requirement | Priority |
|---|---|---|
| FR-M7-01 | Parents MUST be able to set per child: daily time limit, daily AI follow-up allowance (within band caps), journey generation on/off and count, blocked topic categories, conversation review (13–17). | MUST |
| FR-M7-02 | Changes MUST take effect on the child's next request (≤ 60 seconds). | MUST |
| FR-M7-03 | Parents MUST be able to withdraw consent per child at any time; processing stops immediately; deletion per BR-PRV-3. | MUST |
| FR-M7-04 | A **"Report / Tell a grown-up"** control MUST be on every learning screen for all bands. | MUST |
| FR-M7-05 | **Safety protocol:** on self-harm, abuse or danger signals from any learner, the system MUST (a) not generate topic content, (b) show a supportive message with Indian helplines (e.g. Tele-MANAS 14416, Childline 1098) **[A: verify numbers in Phase 6]**, (c) create a P1 safety case, (d) for minors, notify the parent per the approved playbook **[L]**. | MUST |
| FR-M7-06 | Minors MUST NOT be able to share or receive contact details, links or messages with any other user. | MUST |
| FR-M7-07 | Personal-data detection MUST block phone numbers, emails, addresses and others' full names in minors' free text before it reaches the AI provider. | MUST |
| FR-M7-08 | Parents MUST be able to view and delete their child's AI conversation history (9–12; 13–17 per FR-M6-03). | MUST |
| FR-M7-09 | Schedules (school-night limits), bedtime lock. | P2 |

**US-M7-01 · Set limits.**
- AC1: Given I set my 10-year-old's limit to 45 minutes, then after 45 minutes of active use the wind-down screen appears and new activities can't start until midnight IST, unless I extend it with my PIN.
- AC2: Given I set the AI allowance to 0, then my child sees no follow-up input.

**US-M7-02 · Safety protocol.**
- AC1: Given a minor's input classified as a self-harm signal above the high threshold, then no generated content is returned, a supportive message with helplines appears in their language, a P1 case is created and the parent notification is queued per the playbook.
- AC2: Given a score between thresholds, then the supportive message is shown and a P2 case is created for human review.

**US-M7-03 · Withdraw consent.**
- AC1: Given I confirm withdrawal, then the child profile locks immediately, processing stops except deletion and legal retention, and I get a confirmation email with the deletion date.

| Edge case | Expected behaviour |
|---|---|
| Child changes the device clock | Server-side usage accounting is authoritative. |
| Child uses the parent's adult profile | Outside system control; onboarding guidance; adult sessions time out; PIN for child-mode exit. |
| New limit lower than time already used | Effective immediately; wind-down at the next step boundary. |
| Safety classifier false positive | Supportive message (harmless); human review closes the case; parent notified only for P1 per playbook. |
| Parent deletes their account with active children | Blocked until children's profiles are deleted (MVP). |

---

### 6.8 Platform modules (MVP)

#### P1 · AI Gateway & Provider Abstraction
| ID | Requirement | Priority |
|---|---|---|
| FR-P1-01 | All AI calls MUST go through one gateway; product modules MUST NOT call a provider SDK directly. | MUST |
| FR-P1-02 | The gateway MUST support Gemini as primary and at least one configurable fallback model/provider. | MUST |
| FR-P1-03 | Prompts MUST be versioned templates (task, band, language); every call logs template version, model, tokens, latency, cost and outcome (no raw child PII in logs). | MUST |
| FR-P1-04 | All outputs MUST be requested as structured JSON and validated against task schemas; invalid output → one repair attempt → one retry → failure. | MUST |
| FR-P1-05 | Task-based model routing (cheapest model that meets quality for each task), configurable without a deploy. | MUST |
| FR-P1-06 | Provider terms MUST exclude training on BALKADU data; minors' inputs MUST be stripped of identifiers before sending **[L][Q-12]**. | MUST |

#### P2 · Content Validation Pipeline
| ID | Requirement | Priority |
|---|---|---|
| FR-P2-01 | Schema validation (structure, lengths, required fields, band limits). | MUST |
| FR-P2-02 | Safety validation (output moderation against the band tier). | MUST |
| FR-P2-03 | Answer-key verification: deterministic recomputation for arithmetic/algebraic items where possible; an independent AI verifier pass (different prompt and, where possible, a different model) for all items; disagreement → `unverified`. | MUST |
| FR-P2-04 | Language-quality checks for HI/MR (script, language-ID, glossary terms); low score → review queue. | MUST |
| FR-P2-05 | Validation confidence score stored per journey and per item; thresholds configurable. | MUST |
| FR-P2-06 | Human review queue with approve / edit / reject + reason; reviewer identity and diff stored. | MUST |

#### P3 · Safety, Moderation & Consent services
| ID | Requirement | Priority |
|---|---|---|
| FR-P3-01 | Input and output moderation for every free-text input and AI output, with tier-specific thresholds. | MUST |
| FR-P3-02 | PII detection and redaction for minors' inputs (FR-M7-07). | MUST |
| FR-P3-03 | Safety case management with priorities P1–P3 and SLAs (§8). | MUST |
| FR-P3-04 | Consent service (FR-M1-08/09), with notice versioning and re-consent when purposes change. | MUST |
| FR-P3-05 | Immutable audit log for staff access, consent events, policy changes and deletions. | MUST |

#### P4 · Content Library & Skill Map
| ID | Requirement | Priority |
|---|---|---|
| FR-P4-01 | Store journeys, items, answer keys, diagrams and translations with versions and statuses (`draft`, `library-auto`, `in-review`, `library-reviewed`, `unpublished`). | MUST |
| FR-P4-02 | Semantic search (pgvector) over topics/journeys for library-first matching, filtered by band, language and status. | MUST |
| FR-P4-03 | Skill map management (FR-M4-01) via the admin console. | MUST |
| FR-P4-04 | Batch pre-generation jobs for the pilot syllabus (queue-based). | MUST |

#### P5 · Usage Metering & Quotas
| ID | Requirement | Priority |
|---|---|---|
| FR-P5-01 | Per-profile daily counters (follow-ups, generations, explain-it-back grades) reset at midnight IST. | MUST |
| FR-P5-02 | Global and per-day AI budget caps with alerts at 50/80/100%; at 100% the system degrades to library-only mode (no new generation) **[R]**. | MUST |
| FR-P5-03 | Cost per active learner computed daily (dashboard, §10). | MUST |
| FR-P5-04 | Abuse rate limits per account, device and IP. | MUST |

#### P6 · Localisation
| ID | Requirement | Priority |
|---|---|---|
| FR-P6-01 | All UI strings externalised; EN, HI, MR at launch; no hard-coded text. | MUST |
| FR-P6-02 | Language glossary (subject terms per board/medium, e.g. Marathi-medium terminology) used by prompts and validators. | MUST |
| FR-P6-03 | Fonts supporting Devanagari, with correct conjunct rendering on low-end Android. | MUST |
| FR-P6-04 | Date, number and currency formatting per locale (Indian numbering: lakh/crore). | MUST |

*P7 · Analytics is specified in §10.*

#### P8 · Admin & Content Ops Console
| ID | Requirement | Priority |
|---|---|---|
| FR-P8-01 | Role-based access (Reviewer, Moderator, Super Admin) with 2FA. | MUST |
| FR-P8-02 | Review queue, content editor, publish/unpublish, version history. | MUST |
| FR-P8-03 | Safety case inbox with SLA timers and actions. | MUST |
| FR-P8-04 | User support lookup (minimum data shown; access logged with a reason). | MUST |
| FR-P8-05 | Pilot school/class management and weekly class report generation. | MUST |
| FR-P8-06 | Configuration: quotas, model routing, thresholds, feature flags. | MUST |

#### P9 · Notifications
| ID | Requirement | Priority |
|---|---|---|
| FR-P9-01 | Transactional email (OTP fallback, consent confirmations, deletion notices, weekly reports). | MUST |
| FR-P9-02 | SMS for OTP only. | MUST |
| FR-P9-03 | No push notifications to under-13s; teen/adult reminders opt-in only, max 1/day **[R]**. | MUST |
| FR-P9-04 | WhatsApp reports **[Q-10]**. | P2 |

---

## 7. Business rules

### 7.1 Accounts and age (BR-ACC)
| ID | Rule |
|---|---|
| BR-ACC-1 | Only adults (18+) can create accounts. Every under-18 profile belongs to exactly one consenting parent (MVP). |
| BR-ACC-2 | Under-5s cannot have profiles. |
| BR-ACC-3 | Age band is derived from birth year/month, never self-selected; only the parent can correct a child's birth date (max 2 corrections, each logged) **[A]**. |
| BR-ACC-4 | One phone number = one account. |
| BR-ACC-5 | At 18, a teen profile converts to an independent adult account only after the young adult verifies their own contact and accepts terms; parent visibility ends at conversion; unconverted profiles are locked 90 days after the 18th birthday and then deleted **[A][L]**. |
| BR-ACC-6 | Maximum 6 child profiles per parent (MVP) **[A]**. |

### 7.2 Consent and privacy (BR-PRV)
| ID | Rule |
|---|---|
| BR-PRV-1 | No processing of a child's personal data before verifiable parental consent, except what is strictly required to obtain consent **[L]**. |
| BR-PRV-2 | Consent is purpose-specific (learning service; parent reports; school sharing; aggregate quality improvement). School sharing is a separate opt-in. |
| BR-PRV-3 | On consent withdrawal or account deletion: access stops immediately; personal data is deleted within 30 days; consent records and audit logs are kept for the legally required period **[L]**; de-identified aggregates may be kept. |
| BR-PRV-4 | Children's data is never used for advertising, sold, or used to train AI models (by default and in the MVP, without exception). |
| BR-PRV-5 | Minors' AI conversation logs are retained for 90 days for safety and parent review, then deleted (parents can delete sooner) **[A][L]**. |
| BR-PRV-6 | Inactive child profiles (no use for 12 months) are deleted after 30 days' notice to the parent **[A][L]**. |

### 7.3 Content (BR-CNT)
| ID | Rule |
|---|---|
| BR-CNT-1 | Under-13 learners (5–8 and 9–12) see only `library_reviewed` content (D-012, enforced by a database CHECK). |
| BR-CNT-2 | All content served to under-13s must be human-reviewed (covered by BR-CNT-1). Auto-validated content for 13+ and adults is sampled for human review (5% of published versions **[A]**) and its error rate is tracked. |
| BR-CNT-3 | Unverified answer keys never affect mastery or XP. |
| BR-CNT-4 | All AI-generated content is labelled. |
| BR-CNT-5 | A journey requested ≥ 3 times enters the human review queue. |
| BR-CNT-6 | When published content is found wrong, it is unpublished within the safety SLA and affected mastery/XP is recomputed. |
| BR-CNT-7 | No AI-generated images in the MVP; diagrams only from approved templates. |
| BR-CNT-8 | Health, puberty and sexuality-education topics for 9–17 come only from reviewed, curriculum-aligned content. |

### 7.4 AI usage and quotas (BR-AI)
| ID | Rule |
|---|---|
| BR-AI-1 | No unlimited free AI. Defaults per §4.1; band caps: under-13s 0 (no AI free text, D-012), 13–17 max 15 follow-ups/day, adults 5 on the free tier **[A]**. |
| BR-AI-2 | Allowances reset at 00:00 IST. |
| BR-AI-3 | Failed generations, blocked requests and off-topic redirects do not consume allowance. |
| BR-AI-4 | When the global daily AI budget is exhausted, the system serves library content only and says so politely. |
| BR-AI-5 | No upsell or purchase prompts are ever shown to under-18 profiles. |

### 7.5 Rewards (BR-RWD)
| ID | Rule |
|---|---|
| BR-RWD-1 | XP only for learning events (FR-M5-01); never for time or logins. |
| BR-RWD-2 | Daily XP cap 300 **[A]**. |
| BR-RWD-3 | Items answered in < 1 second earn no XP **[A]**. |
| BR-RWD-4 | No learner-to-learner comparison or leaderboards (MVP). |
| BR-RWD-5 | No loss-aversion messaging (e.g. "You'll lose your streak!") for under-13s. |

### 7.6 Time and wellbeing (BR-TIM)
| ID | Rule |
|---|---|
| BR-TIM-1 | Default time limits per §4.1; parents may change them within the ranges. |
| BR-TIM-2 | "Active time" counts only foreground time with interaction in the last 2 minutes **[A]**. |
| BR-TIM-3 | When the limit is reached, the current item may be finished; then wind-down. |

### 7.7 Schools (BR-SCH)
| ID | Rule |
|---|---|
| BR-SCH-1 | A child joins a class only with explicit parent opt-in to school sharing. |
| BR-SCH-2 | Teachers see first name + last initial, mastery and completion; never conversations, time-of-day patterns or safety-case details. |
| BR-SCH-3 | Class codes expire at the end of the term or after 90 days, whichever is earlier. |

---

## 8. Non-functional requirements

| ID | Category | Requirement (MVP) |
|---|---|---|
| NFR-01 | Performance: web | Largest Contentful Paint ≤ 2.5s at p75 on a mid-range Android (≈ ₹10k, 3–4 GB RAM) over 4G; JS bundle for the learner app ≤ 250 KB gzipped initial **[A]**. |
| NFR-02 | Performance: library journey | Serve a library journey in ≤ 1.5s p95 (server time ≤ 500 ms p95). |
| NFR-03 | Performance: generation | First Understand card ≤ 6s p95; full validated journey ≤ 20s p95 **[A]**; progress indicator throughout. |
| NFR-04 | Performance: follow-up | Answer ≤ 5s p95. Explain-it-back grade ≤ 6s p95. |
| NFR-05 | Availability | 99.5% monthly for core learning (library serving, activities, progress) during the pilot; AI features may degrade independently (graceful degradation). |
| NFR-06 | Scalability | Support 2,000 daily active learners and 200 concurrent learners at pilot with headroom to 10× without re-architecture **[A]**. |
| NFR-07 | Reliability | No loss of evidence/attempts: offline queue + idempotent sync; RPO ≤ 24h, RTO ≤ 8h for the pilot. |
| NFR-08 | Device support | Android Chrome 100+ (primary), desktop Chrome/Edge/Firefox/Safari latest-2, iOS Safari 16+; screens 320px+. |
| NFR-09 | Offline / PWA | Installable PWA; app shell cached; last 5 library journeys available offline; data-saver mode (no auto-play audio, compressed assets). |
| NFR-10 | Accessibility | WCAG 2.1 AA; touch targets ≥ 44px (≥ 48px for 5–8); captions/transcripts for audio; no information by colour alone; respects reduced motion. |
| NFR-11 | Localisation | 100% UI string coverage in EN/HI/MR at release; Devanagari rendering verified on target devices. |
| NFR-12 | Cost | AI cost < ₹15 per active learner per month (G4); infra budget ceiling per month set by the founder **[Q-18]**. |
| NFR-13 | Observability | Structured logs, metrics, traces for API and AI gateway; alerting on error rate > 2%, p95 latency breaches, AI budget thresholds, moderation-queue SLA breaches. |
| NFR-14 | Safety SLAs | P1 safety cases acknowledged ≤ 2h (08:00–22:00 IST) and ≤ 8h overnight; P2 ≤ 24h; P3 ≤ 72h **[A]**; wrong-content unpublish ≤ 24h. |
| NFR-15 | Maintainability | Provider-agnostic AI layer; versioned prompts and schemas; automated tests for validators and business rules (coverage targets in Phase 9). |
| NFR-16 | Data residency | Personal data stored in an India region **[A][L]**; AI provider region and transfer terms per counsel. |
| NFR-17 | Usability | First journey started ≤ 90 seconds after signup for adults; parent setup of one child ≤ 4 minutes (median) **[A]**. |

---

## 9. Security and privacy requirements

### 9.1 Security (SEC)
| ID | Requirement |
|---|---|
| SEC-01 | TLS 1.2+ everywhere; HSTS; secure, HttpOnly, SameSite cookies. |
| SEC-02 | Encryption at rest for databases, backups and object storage; secrets in a managed secret store (never in code or client). |
| SEC-03 | OTP: 6 digits, 5-minute expiry, max 5 attempts, rate limits per phone/IP/device; SMS pumping protection. |
| SEC-04 | Passwords (teens) hashed with Argon2id or bcrypt (cost per Phase 4); PINs hashed and rate-limited. |
| SEC-05 | Role-based access control enforced server-side for every endpoint; object-level authorization (a parent can access only their own children). |
| SEC-06 | 2FA for all staff roles; staff access to learner data logged with a reason; least privilege. |
| SEC-07 | OWASP ASVS Level 2 as the baseline; OWASP Top 10 and LLM Top 10 (prompt injection, insecure output handling, data leakage) addressed in Phase 9. |
| SEC-08 | Prompt-injection defences: user content is never placed in system instructions; output schemas are enforced; AI outputs are rendered as text (no HTML/script execution); links only from the allow-list. |
| SEC-09 | Input validation and output encoding on all fields; file upload not available in the MVP. |
| SEC-10 | Dependency and container vulnerability scanning in CI; no critical/high vulnerabilities at release. |
| SEC-11 | Backups daily, encrypted, restore-tested before the pilot. |
| SEC-12 | Security incident and personal-data-breach response plan, including notification to the Data Protection Board and affected users within the timelines required by the DPDP Rules **[L]**. |
| SEC-13 | Abuse prevention: rate limiting, bot protection on signup (privacy-respecting; no tracking-based CAPTCHAs for child flows **[R]**). |
| SEC-14 | Pre-pilot penetration test or a structured security review (Phase 9). |

### 9.2 Privacy (PRV)
| ID | Requirement |
|---|---|
| PRV-01 | Privacy notice and consent notice in plain language, in EN/HI/MR, itemising data, purposes, retention, rights and grievance contact **[L]**. |
| PRV-02 | Data minimisation: no child photos, surnames (optional), precise location, contacts or device advertising IDs. |
| PRV-03 | No third-party advertising or tracking SDKs anywhere in the product; analytics are first-party or privacy-preserving and carry no cross-site identifiers. |
| PRV-04 | Rights: access, correction, erasure, grievance redressal and nomination, as required by the DPDP Act; requests fulfilled within the statutory timelines **[L]**. |
| PRV-05 | A Grievance Officer is named and contactable in-app and in the policy. |
| PRV-06 | Processor agreements (AI provider, hosting, SMS, email) with no-training, confidentiality, deletion and breach-notification clauses **[L]**. |
| PRV-07 | Data protection impact assessment (DPIA-style review) before the pilot, focused on children's data and AI processing **[R][L]**. |
| PRV-08 | Analytics on minors' profiles are limited to product-quality and learning metrics, aggregated where possible; no behavioural profiling for non-learning purposes **[L][Q-8]**. |
| PRV-09 | Pseudonymised identifiers in analytics and AI-gateway logs; no raw names or contact details. |
| PRV-10 | School data sharing under a written agreement with each pilot school (roles, purposes, retention) **[L][Q-7]**. |

---

## 10. Analytics and KPIs

### 10.1 KPI tree
| Level | KPI | Definition | MVP target |
|---|---|---|---|
| North star | **Weekly Mastered Skills per Active Learner (WMS)** | Skills reaching `mastered` in the week ÷ weekly active learners | Baseline in pilot month 1; +20% by pilot end **[A]** |
| Learning | Mastery gain | Post minus pre diagnostic score (pilot chapters), percentage points | ≥ 15 pp |
| Learning | Journey completion rate | Journeys reaching Evaluate ÷ journeys started | ≥ 40% |
| Engagement | D1 / D7 / D30 retention | Learners active on day N after first journey | D7 ≥ 30%, D30 ≥ 15% |
| Engagement | Weekly goal attainment | Learners meeting their weekly goal ÷ WAL | ≥ 35% **[A]** |
| Parent trust | Weekly report open rate | Opens ÷ delivered | ≥ 50% |
| Parent trust | Parent NPS | 0–10 survey at weeks 2 and 8 | ≥ 30 **[A]** |
| Quality | Content error rate | Confirmed wrong items ÷ sampled items | < 1% |
| Quality | Library hit rate | Requests served from library ÷ all journey requests | ≥ 80% by pilot end |
| Safety | Critical incidents | Confirmed harmful content/contact reaching a child | 0 |
| Safety | P1 SLA compliance | P1 cases acknowledged within SLA | 100% |
| Cost | AI cost per active learner per month | AI spend ÷ monthly active learners | < ₹15 |
| Commercial | Willingness to pay | Engaged families accepting a pre-order offer | ≥ 10% |
| Commercial | School conversion | Pilot schools signing paid terms | ≥ 1 |
| Positioning (D-001) | Adult share | Adult learners ÷ all active learners | ≥ 15% **[A][Q-2]** |

All KPIs MUST be segmentable by **age band, language, acquisition channel (school/consumer) and city**.

### 10.2 Event taxonomy (MVP, minimum)
| Event | Key properties (no PII) |
|---|---|
| `account_created` | role, band, language, channel |
| `consent_completed` / `consent_withdrawn` | method, notice_version |
| `profile_created` | band, access_mode |
| `journey_requested` | source (catalogue/search/recommendation/free-text), band, language, served_from (library/generated), safety_outcome |
| `journey_step_viewed` | step_type, journey_id, content_version |
| `journey_completed` | duration_bucket, items_scored, items_correct |
| `activity_attempted` | type, verified, correct, attempt_no, hints_used, time_bucket |
| `followup_asked` | allowance_remaining, moderation_outcome, latency_bucket |
| `mastery_changed` | skill_id, from_state, to_state |
| `xp_awarded` / `badge_awarded` / `level_up` | reason |
| `limit_reached` | type (time/ai) |
| `report_submitted` | target_type, reason |
| `safety_case_created` | priority, category |
| `parent_report_sent` / `parent_report_opened` | — |
| `control_changed` | control_type |
| `ai_call` (gateway) | task, model, tokens_in/out, cost, latency, outcome |

### 10.3 Dashboards (internal, MVP)
1. **Pilot health:** WAL, retention cohorts, completion, WMS, by band/language/channel.
2. **Learning outcomes:** diagnostics pre/post per chapter and school.
3. **AI cost & quality:** cost per learner, library hit rate, validation pass rate, error reports.
4. **Safety:** cases by priority, SLA compliance, blocked-request trends (aggregated).

### 10.4 Analytics privacy rules
- First-party analytics only; events keyed by pseudonymous IDs; no free-text content in analytics events.
- Minors' events are retained ≤ 13 months, then aggregated **[A][L]**.
- No experimentation on under-13s involving rewards, time or emotional messaging **[R]**; copy/UI A/B tests are allowed after review.

---

## 11. Global error and edge cases

| ID | Situation | Expected behaviour | User message (tone) |
|---|---|---|---|
| ERR-01 | No internet | Cached shell + offline journeys; queue attempts | "You're offline. Your downloaded lessons still work." |
| ERR-02 | Slow network | Data-saver suggestion; skeleton loaders; no auto-play media | "Slow connection: switching to light mode." |
| ERR-03 | AI provider down | Fallback model → library-only mode; no allowance consumed | "New lessons are taking a break. Try these ready lessons." |
| ERR-04 | AI budget exhausted (global) | Library-only mode until reset | Same as ERR-03 (never mention cost to children) |
| ERR-05 | Validation failure | Retry once → related library journeys | "We couldn't build a reliable lesson on this yet." |
| ERR-06 | Session expired | Re-auth preserving the current journey position | "Please sign in again. We saved your place." |
| ERR-07 | Server error (5xx) | Retry with backoff; error ID shown for support | "Something went wrong on our side. Please try again." |
| ERR-08 | Rate limit hit | Clear wait time | "Too many tries. Please wait 15 minutes." |
| ERR-09 | Content unpublished mid-use | Save progress; alternative offered | "This lesson is being improved." |
| ERR-10 | Consent missing/withdrawn | Profile locked; parent guidance | Child: "Ask your grown-up to open BALKADU." |
| ERR-11 | Unsupported browser | Minimal page with supported browsers | — |
| ERR-12 | Clock skew / time-zone change | Server time authoritative (IST) | — |
| ERR-13 | Duplicate tabs/devices active | Last-write-wins for position; attempts idempotent | — |
| ERR-14 | Storage full (offline cache) | Evict oldest downloaded journeys | "We removed older offline lessons to save space." |
| ERR-15 | Moderation service down | Fail **closed** for minors' free text (input disabled); library content still available | "Questions are paused right now. Keep learning with lessons!" |

---

## 12. Phase 2 features

*Months 6–18, gated on MVP results.*

| Area | Features |
|---|---|
| Schools | Teacher dashboard; class journeys and assignments; school admin (U11); school-provisioned accounts; school licences and invoicing |
| Activities | Drawing (with on-device or reviewed recognition), speaking (pronunciation and explain-aloud; voice-data consent review), puzzles, coding for 13+ |
| Learning Studio | Voice input/output tutor (9+), photo-of-textbook questions (13+), multi-week courses, more languages based on demand |
| Intelligence | Cross-subject knowledge graph (pgvector), spaced repetition, difficulty calibration from aggregate data |
| Rewards | Certificates (evidence-based), family challenges, class goals |
| Parent | Schedules/bedtime lock, multiple guardians, profile transfer, WhatsApp reports **[Q-10]** |
| Monetisation **[Q-3]** | Family Plus (yearly/monthly), AI credit packs (adults/parents), topic/exam packs, certificates; UPI payments; entitlements service |
| Platform | Flutter Android app; Google sign-in for adults |

## 13. Future features

*18 months+. Each needs its own PRD and safety review.*

| Module | Features | Precondition |
|---|---|---|
| Educational reels | Short, reviewed educational videos tied to journeys | Evidence that they support learning, not screen time (D-002); moderation and licensing pipeline |
| Learner news | Age-appropriate news and science digests | Editorial review capacity |
| Creator ecosystem | Verified teacher-creators publish journeys (U12) | Verification, payouts, content QA |
| Marketplace | Paid journeys/courses, school marketplace | Payments, tax compliance, creator programme |
| Proprietary intelligence | Sequence models of what produces mastery | Consented, de-identified aggregate data; legal review |
| Institutional | District/CSR dashboards, offline-first edition, SSO, APAAR integration **[Q-9]** | School traction |
| Global | iOS, international markets and languages | Positive India unit economics |

---

## 14. Assumptions, open questions, dependencies

### 14.1 Key assumptions adopted in this PRD (to validate)
- A1: Default allowances, time limits, XP values and thresholds in §4, §6 and §7 are starting values to tune in the pilot.
- A2: Marathi and Hindi AI output can reach reviewer-acceptable quality for the pilot syllabus with glossary support.
- A3: The verifiable-consent mechanism can be implemented without excessive friction (legal confirmation pending).
- A4: Parents accept email for weekly reports in the MVP.
- A5: ~~9–12 learners may use moderated, journey-scoped free-text follow-ups.~~ Replaced by D-012: no AI free text for under-13s in the MVP.

### 14.2 Open questions affecting this PRD
Q-2 (success criteria and adult-share target), Q-3 (optional purchases), Q-6/Q-7/Q-8 (DPDP legal confirmations), Q-10 (WhatsApp), Q-12 (Gemini models, pricing, terms), Q-16 (boards), Q-17 (reviewers), Q-18 (AI budget). See [OPEN_QUESTIONS.md](../07-execution/OPEN_QUESTIONS.md).

### 14.3 Dependencies
| Dependency | Needed for | Owner |
|---|---|---|
| Legal counsel: consent mechanism, retention, school agreements, breach process | M1, M7, P3, BR-PRV | Founder + counsel |
| Content reviewers (Marathi, Maths/Science) | P2 review queue, BR-CNT-2 | Founder |
| Pilot syllabus skill map | M4, P4 | Founder + reviewer |
| Gemini account, terms, pricing confirmation; fallback provider | P1 | Founder |
| SMS/email providers (Indian DLT registration for SMS) | M1, P9 | Founder |
| Pilot schools (2–3) and class codes | M6 class report, J7 | Founder |
| UX system (Phase 3), architecture (Phase 4), schema (Phase 5), AI engine spec (Phase 6), API design (Phase 7) | Build | Team |

---

## 15. Glossary
| Term | Meaning |
|---|---|
| Journey | A structured learning unit following the core loop (Discover → Recommend) |
| Library | Stored, validated journeys and items reused across learners |
| `library-reviewed` / `library-auto` | Human-reviewed / automatically validated library content |
| Verified answer key | An answer key that passed recomputation, independent AI verification, or human review |
| Evidence | A recorded learning attempt used to compute mastery |
| Mastery | 0–100 estimate of a learner's command of a skill; "mastered" needs ≥ 80 across ≥ 2 days |
| Allowance | Daily quota of AI-powered actions per profile |
| Band / tier | Age band (5–8, 9–12, 13–17, 18+) and its safety policy tier (T1–T4) |
| Child mode | Locked learner experience on a parent's device, exited with the parent PIN |
| WAL | Weekly active learners |
| WMS | Weekly Mastered Skills per active learner (north-star metric) |
| DPDP | India's Digital Personal Data Protection Act 2023 and Rules 2025 |
