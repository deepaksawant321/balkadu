# BALKADU · Product Module Catalogue & Dependencies

**Status:** Draft for founder review · **Date:** 2026-11-28
**Legend:** **[R]** recommendation · **[A]** assumption · **[Q-n]** open question
Scope tags: **MVP** = pilot release · **P2** = growth (months 6–18) · **P3** = platform (18 months+) · **Future** = module 8 in the brief

The eight product modules come from the founder brief. The **platform modules (P-x)** are added by the team **[R]**: the product modules can't work safely or affordably without them.

---

## 1. Product modules

### M1 · Authentication & Learner Profiles: **MVP**
- **Purpose:** Accounts, family structure, age bands, language, consent.
- **MVP capabilities:** Phone OTP or email login for adults and parents. A parent creates child profiles (5–17). Teen (13–17) login linked to a parent. Age band and language preference. Verifiable parental consent flow. Profile deletion and data export.
- **Later:** School-provisioned accounts (P2), SSO for schools (P3), APAAR/school ID integration **[Q-9]**.
- **Depends on:** P3 Consent & Safety, P6 Localisation.

### M2 · AI Learning Studio: **MVP (core)**
- **Purpose:** Turn any topic into a structured, levelled learning journey.
- **MVP capabilities:** Topic discovery (search, curated catalogue, free-text question). Journey generation as **structured JSON** (lesson steps, examples, diagram spec, check questions). Age and language adaptation. A limited "ask a follow-up" within the daily allowance. Library-first: serve a validated journey if one exists, otherwise generate, validate, cache and serve.
- **Later:** Voice in and out (P2), multimodal (photo of a textbook page, P2 with care for under-13s), long multi-week journeys (P2).
- **Depends on:** P1 AI Gateway, P2 Content Validation, P3 Safety, P4 Content Library, M4 (to personalise), P5 Metering.

### M3 · Activity Engine: **MVP (reduced)**
- **Purpose:** Practise, create and evaluate.
- **MVP activity types [R]:** MCQ quiz, matching, fill-in-the-blank, flashcards, and "explain it back" (a short text answer graded against a rubric, 13+ and adults only).
- **Deferred:** Drawing (P2), speaking (P2, needs speech models and consent review for voice data of children), puzzles (P2), simulations (P3), coding (P2 for 13+).
- **Depends on:** P2 Content Validation (answer keys), P4 Content Library, M4 (to record evidence).
- **Note:** The `web/` prototype already has quiz, drawing and speaking components. The UI patterns may be reusable in Phase 8 after architecture review.

### M4 · Learning Intelligence: **MVP v0**
- **Purpose:** Know what the learner knows, and what to do next.
- **MVP v0 [R]:** A skill map per subject (a curated topic → skill tree for the pilot syllabus, not a full knowledge graph). An evidence log (activity attempts and results). A simple mastery model per skill (e.g. Elo- or BKT-style score). Rule-based recommendations ("practise shaky skills", "next skill in the tree").
- **P2:** Cross-subject knowledge graph using pgvector similarity, spaced repetition, difficulty calibration from aggregate data.
- **P3:** Proprietary models of which sequences produce mastery (requires consented, de-identified aggregate data).
- **Compliance note:** Must stay "educational evidence", purpose-limited and parent-visible, not behavioural monitoring **[Q-8]**.
- **Depends on:** M3 evidence, P4 skill map.

### M5 · Reward Engine: **MVP**
- **MVP:** XP for completed journeys and mastered skills, levels, ~15 learning badges, and a gentle weekly goal (not loss-aversion streaks for under-13s **[R]**).
- **P2:** Milestone certificates (possible paid item), family challenges, school class goals.
- **Rule:** No rewards for time spent (brief principle). No leaderboards across strangers.
- **Depends on:** M3, M4.

### M6 · Learning Dashboard: **MVP (basic)**
- **MVP:** Learner view (my skills, journeys, XP). Parent view per child (skills mastered, time spent, topics explored, flagged safety events), plus a weekly email or WhatsApp summary **[Q-10: WhatsApp messaging cost and consent]**.
- **P2:** Teacher and class dashboard, school admin.
- **Depends on:** M4, M5, M7.

### M7 · Parent Controls & Child Safety: **MVP**
- **MVP:** Consent management. Daily AI allowance and time limits per child. Topic restrictions. Visibility of AI conversations for under-13s. Report a problem. Delete data.
- **Depends on:** P3, M1.

### M8 · Future modules: **not in MVP**
| Module | Earliest | Precondition |
|---|---|---|
| Educational reels | P2–P3 | Content moderation pipeline, licensing, a decision that reels support learning rather than screen time |
| News for learners | P3 | Editorial review capacity |
| Creator ecosystem | P3 | Teacher verification, payouts, content QA |
| Schools (full product) | P2 | Pilot evidence from 2+ schools |
| Marketplace | P3 | Creators plus payments plus a tax and compliance setup |

## 2. Platform modules (added) [R]

| ID | Module | Why it's needed | Scope |
|---|---|---|---|
| P1 | **AI Gateway / Provider Abstraction** | Brief principle: separate the provider from learning logic. Gemini first, swappable. Prompt templates, retries, fallbacks, structured output. | MVP |
| P2 | **Content Validation Pipeline** | Brief principle: never trust generated answers. Schema validation, a second-pass AI verifier, rule checks (e.g. maths answer recomputation), human review queue, confidence score. | MVP |
| P3 | **Safety, Moderation & Consent** | Age-band policies, input and output moderation, blocked topics, consent records, audit log. | MVP |
| P4 | **Content Library & Skill Map** | Stores validated journeys, activities and answer keys, mapped to skills and syllabus. Enables generate once, serve many. | MVP |
| P5 | **Usage Metering & Quotas** | Daily AI allowance, cost per learner tracking, abuse limits. | MVP |
| P6 | **Localisation (EN/HI/MR)** | UI strings and content language. Translation quality review for Marathi. | MVP |
| P7 | **Analytics & Experimentation** | Privacy-preserving product analytics (no third-party ad SDKs for child profiles). | MVP (minimal) |
| P8 | **Admin & Content Ops Console** | Review queue, content editing, user support, safety reports. | MVP (minimal) |
| P9 | **Notifications** | Parent reports, reminders (email first, WhatsApp later). | MVP (email) |
| P10 | **Payments & Entitlements** | Family plan, credit packs, school invoices. | P2 (or late MVP if H5 passes) |

## 3. Dependency graph

```mermaid
flowchart TD
  P3[P3 Safety & Consent] --> M1[M1 Auth & Profiles]
  P6[P6 Localisation] --> M1
  M1 --> M7[M7 Parent Controls]
  P1[P1 AI Gateway] --> P2[P2 Content Validation]
  P2 --> P4[P4 Content Library & Skill Map]
  P3 --> M2
  P4 --> M2[M2 AI Learning Studio]
  P5[P5 Metering] --> M2
  P4 --> M3[M3 Activity Engine]
  M2 --> M3
  M3 --> M4[M4 Learning Intelligence]
  P4 --> M4
  M4 --> M2
  M3 --> M5[M5 Rewards]
  M4 --> M5
  M4 --> M6[M6 Dashboard]
  M5 --> M6
  M7 --> M6
  P8[P8 Admin & Content Ops] --> P2
  M6 --> P9[P9 Notifications]
  P10[P10 Payments] -.P2.-> M1
```

## 4. Suggested build order (for Phase 8 planning; to be confirmed after architecture) [R]
1. **Foundations:** P6, P3 (policies), M1 + consent, P7 minimal.
2. **Content core:** P1, P2, P4 (skill map for the pilot syllabus), P8 review queue.
3. **Learning experience:** M2 journeys, then M3 (4–5 activity types).
4. **Intelligence & motivation:** M4 v0, M5.
5. **Visibility & control:** M7, M6, P9.
6. **Cost & scale guardrails:** P5 throughout, with load and cost tests before the pilot.

**Critical path:** P1 → P2 → P4 → M2 → M3 → M4. Content validation is the hardest and most underestimated part **[A]**.
