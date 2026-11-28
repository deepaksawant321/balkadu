# BALKADU · User Journeys

Part of the [PRD](PRODUCT_REQUIREMENTS.md). Screen-level detail: [SCREEN_CATALOGUE.md](../02-design/SCREEN_CATALOGUE.md).

## Journeys

Each journey lists the happy path and the key alternate paths. Screen-level detail comes in Phase 3 (UX).

### J1 · Adult signs up and completes a first journey (MVP)
1. Guest lands on the home page (all-ages positioning; sample journeys).
2. Taps **Start learning** → chooses language (EN/HI/MR) → enters birth year (neutral age gate).
3. Age ≥ 18 → phone OTP (or email magic link) → accepts Terms & Privacy Notice (in chosen language).
4. Onboarding: picks 1–3 interests (optional) and a learning goal (optional).
5. Home shows "Continue / Recommended / Learn anything" → types "How do vaccines work?"
6. Topic is classified → library match found → journey opens (Understand step).
7. Moves through Visualise (diagram) → Practise (5 questions) → Explain-it-back → Evaluate (feedback, mastery update) → Recommend (2 next journeys).
8. Earns XP and the "First Journey" badge.
- **Alt A:** No library match → generation (streamed); if validation fails → fallback message and a related catalogue journey is offered (see §6.2 edge cases).
- **Alt B:** Age < 18 entered → routed to "Ask your parent to set up BALKADU", with a parent-invite link (no data stored except the language choice).
- **Alt C:** OTP not received → resend after 30s (max 3) → email option.

### J2 · Parent signs up, gives consent and creates child profiles (MVP)
1. Adult signup as in J1 steps 1–3; selects **"I'm also setting up for my child(ren)"** (or later via Family → Add child).
2. Parent completes **verifiable parental consent** **[L][Q-6]**: confirms they are the parent/guardian, is verified per the approved mechanism (see §6.1 FR-M1-08), and reviews a plain-language consent notice (purposes, data collected, rights, retention) in their language.
3. Creates the child profile: first name or nickname, birth year and month, language, (optional) school and class, avatar (pre-set).
4. System assigns the age band. 5–8 → child mode; 9–12 → choose child mode or a login (username + PIN); 13–17 → teen login (username + password).
5. Parent reviews default controls for the band (AI allowance, time limit, topics) and adjusts or accepts.
6. Parent can hand the device to the child (child mode) or share the login credentials.
- **Alt A:** Child's age computes to < 5 → blocked with explanation.
- **Alt B:** Consent verification fails → the profile is saved as "pending consent"; the child cannot use it; reminder after 24h; auto-delete after 7 days **[A]**.
- **Alt C:** Parent declines optional data (school) → allowed; class-code features are unavailable.

### J3 · Little Learner (5–8) session in child mode (MVP)
1. Parent opens BALKADU → taps the child's avatar → child mode starts (time budget visible as a friendly meter).
2. Mascot greets in the child's language with audio; shows 3 "adventures" from the curated catalogue.
3. Child taps an adventure → narrated, picture-led explanation → tap-MCQ and matching → stars and a sticker.
4. When the time budget is reached → gentle wind-down screen ("Great learning today!") → session locks; exiting needs the parent PIN.
- **Alt:** Child taps "Tell a grown-up" on any screen → flags the content to the parent and the moderation queue.

### J4 · Explorer (9–12) learns a school topic (MVP)

> D-012: under-13s have no AI follow-ups in the MVP. The follow-up step and Alt A/B below describe a possible later version with grounded answers only.
1. Explorer opens their profile (child mode or PIN login).
2. Home: "Your next skill: Fractions – comparing" (from the skill map) + "Curious about…".
3. Starts the journey → Understand (Marathi, local example: sharing bhakri) → Visualise (fraction-bar diagram) → asks follow-up "Why is 1/3 bigger than 1/4?" (allowance 4/5 left).
4. Practise: 6 questions; 2 wrong → hints → retry.
5. Evaluate: mastery for "comparing fractions" rises to 62 (not yet mastered) → Recommend: "Practise again tomorrow" + 1 easier review.
6. Earns XP; weekly goal progress updated.
- **Alt A:** Follow-up hits a T2 blocked topic → friendly redirect; event recorded for the parent report.
- **Alt B:** Allowance exhausted → "You've used today's questions. Try the practice, or come back tomorrow!" (no upsell shown to children).
- **Alt C:** Time limit reached mid-activity → current question can be finished, then wind-down.

### J5 · Teen (13–17) uses their own login (MVP)
1. Teen logs in with username + password (created by the parent; the teen sets their own password at first login).
2. Uses "Learn any topic" ("Explain photosynthesis for Class 9 Maharashtra board") → journey with explain-it-back.
3. Teen sees what the parent can see (transparency panel: "Your parent can see your progress and topics").
- **Alt:** Teen forgets the password → reset approved via the parent's account (MVP), or teen phone OTP if the parent added the teen's phone **[A]**.

### J6 · Parent reviews progress and changes controls (MVP)
1. Parent receives the weekly email report (per child: skills mastered, journeys completed, time spent, topics explored, safety flags).
2. Opens the parent dashboard → selects a child → sees the skill map, recent activity, and AI follow-up history (teens only, and only if review is enabled; under-13s have none, D-012).
3. Changes the AI allowance from 5 to 3 and blocks a topic category → saved; effective immediately (next request).
- **Alt:** Parent withdraws consent → confirmation dialog → child's profile is deactivated immediately and scheduled for deletion per retention rules (§7 BR-PRV).

### J7 · Pilot teacher and class code (MVP lite)
1. Super Admin creates a pilot school and class, and issues a class code to the teacher (offline onboarding).
2. Teacher shares the code with parents (letter/WhatsApp from the school).
3. Parent enters the code in the child profile → consents to share **progress summaries** with the school → child joins the class.
4. Each week, Super Admin generates the class report (CSV/PDF) and sends it to the teacher: per student mastery on assigned chapters, completion counts; no conversation text.
- **Alt:** Parent doesn't consent to sharing → child can still use BALKADU; is not linked to the class.

### J8 · Content reviewer validates generated content (MVP)
1. Pilot-syllabus journeys are pre-generated in batches → automated validation (schema, verifier, maths recomputation) → review queue.
2. Reviewer opens an item → sees the content, answer keys, validator flags, language → approves, edits and approves, or rejects with a reason.
3. Approved items are published to the library with status `reviewed`; rejected items are regenerated or written manually.
- **Alt:** Reviewer finds an error in already-published content → unpublish → affected attempts are re-scored or excluded from mastery (BR-CNT-6).

### J9 · Safety report handling (MVP)
1. A learner or parent taps **Report** on a journey step/answer → selects a reason → optional comment.
2. The item is hidden for that learner immediately; a case is created with priority (P1 if self-harm/sexual/contact).
3. A moderator reviews within SLA (§8) → actions: unpublish content, adjust policy, contact the parent, or close as no-issue.
4. The reporter (or the parent, for a child) receives an outcome notice.

### J10 · Data export and deletion (MVP)
1. Parent or adult opens Settings → Privacy → **Download my data** (JSON + readable PDF summary, emailed link valid 7 days) or **Delete**.
2. Delete adult account → if they have child profiles, they must delete or (P2) transfer them first.
3. Confirmation with a 7-day grace period **[A]** → hard deletion of personal data within 30 days; aggregate, de-identified statistics retained.

### J11 · Low connectivity / offline (MVP)
1. Learner opens a journey on a weak connection → the page loads the cached shell; the journey is fetched in compressed form.
2. Offline: the last 5 started or downloaded journeys (library content only) are available, with activities; attempts queue locally and sync later.
3. AI follow-ups and generation show "Needs internet".

### J12 · Returning learner and recommendations (MVP)
1. Learner opens the app after 3 days → "Welcome back" (no guilt messaging) → "Quick review: 3 questions on skills that are fading" + continue journey.

---

