# BALKADU · Screen Catalogue

**Version:** 0.1 · **Date:** 2026-11-28
Each screen lists its **purpose, users, layout by breakpoint, content and components, states, interactions, copy, analytics, accessibility, and the PRD requirements it covers**. Component names refer to [04-component-library.md](UX_SPECIFICATION.md). Mockups: [design canvas](https://claude.ai/artifact/48j7gMy9iECHVMKVPMJD82).

Screen IDs: `S-PUB` public · `S-LRN` learner · `S-STU` studio · `S-ACT` activities · `S-RWD` rewards/progress · `S-KID` Sprout · `S-PAR` parent · `S-SCH` school (P2).

---

## S-PUB-01 · Landing page (`/`)
**Purpose:** Position BALKADU as an all-ages learning companion (D-001); convert visitors to "Start learning", and parents to "Set up for my family". **Users:** Guests (adults, parents, teachers).

| Section (top → bottom) | Content | Components |
|---|---|---|
| Top bar | Logo; links: How it works, Families, Schools, Safety; language switcher (EN/हिं/मराठी); Sign in; **Start learning** (primary) | `TopBarPublic`, `LanguageSwitcher`, `Button` |
| Hero | H1: "Learn anything. Really understand it."; sub: "Turn any topic into a guided journey (see it, practise it, prove it) in English, Hindi or Marathi."; CTAs: Start learning · Set up for my family; visual: the **Journey Ring** wrapped around a live sample journey card ("How do vaccines work?" → step chips) | `Hero`, `JourneyRing`, `JourneyPreviewCard` |
| Age strip | "One companion for the whole family": 4 cards (Little learners 5–8, Explorers 9–12, Teens 13–17, Adults), each a small preview of its skin, not cartoon-only | `AgeBandCard` ×4 |
| How it works | The 7-step loop as a horizontal ring-segment timeline with a one-line description per step | `LoopTimeline` |
| Not a chatbot | Side-by-side: "Ask a chatbot → an answer" vs "BALKADU → a journey + practice + proof of learning" | `ComparisonPanel` |
| For parents | Safety-by-design bullets (consent, no ads, limits, visible progress), with a sample parent-report card | `FeatureList`, `ParentReportPreview` |
| For schools | "Bring BALKADU to your classroom": pilot programme CTA (contact form, P2 page) | `CTASection` |
| Languages | EN / HI / MR sample of the same card | `LanguageShowcase` |
| Trust | Privacy commitments (no child data for ads or training), DPDP compliance statement **[L]**, grievance contact | `TrustBand` |
| Footer | Links, policies, language, © | `Footer` |

**Layout:** xs: single column, hero visual below the CTAs, age cards in a horizontal scroll-snap row (shows 1.2 cards). md: hero 2-col; age cards 2×2. lg/xl: hero 7/5 split; age cards 4-up; 96px section spacing.
**States:** language switch reloads copy without a page jump. **Analytics:** `landing_cta_clicked {cta, section}`.
**Copy rule:** no invented statistics or testimonials until real data exists. **A11y:** the hero ring is decorative (`aria-hidden`); the CTAs are real links.

---

## S-PUB-02 · Age gate & signup (`/start`)
Covers PRD J1/J2, FR-M1-01…03.
1. **Language** (3 large choices, each in its own script).
2. **Birth year**: a scrolling list, no default, the neutral question "What year were you born?"
3. Branch: 18+ → **phone/email** → **OTP** (6 single-digit boxes, autofill `one-time-code`, resend countdown) → **Terms** (plain-language summary + full link, checkbox) → onboarding. Under 18 → **"Ask a parent"** screen with a share link (WhatsApp/copy), and nothing stored.
**Layout:** a centred card, max 440px on all breakpoints; progress dots (3). **Errors:** wrong OTP ("That code doesn't match. 4 tries left."), lockout (15 min), SMS failed → "Send by email instead". **Components:** `StepCard`, `YearPicker`, `OtpInput`, `Checkbox`, `Button`.

## S-PUB-03 · Onboarding (adults/parents)
- Q1: "Who's learning?": Just me / Me and my child(ren) / I'm a teacher.
- Q2 (optional): interests (chips) + goal (chips: "Understand school topics", "Learn a new skill", "Help my child", "Curiosity").
- Parent path → `S-PAR-04` (consent & add child).
- Done → learner home with a first-run "Start your first journey" card.

---

## S-LRN-01 · Learner home (`/app`)
Covers FR-M4-06, FR-M5-05, FR-M6-01, J4/J12. **Skins:** Explorer, Focus, Studio (Sprout uses S-KID-01).

| Region | Content | Components |
|---|---|---|
| Greeting | "Good evening, Aarav" + weekly goal ring ("2 of 3 journeys this week") | `GreetingHeader`, `GoalRing` |
| Continue | The unfinished journey with ring progress and "Continue · Step 4 of 7" | `ContinueCard` (primary) |
| Up next (recommended) | 3–5 cards: review fading skill (clock icon), practise skill, next skill, curiosity topic; each shows a "Because…" reason | `RecommendationCard` ×n |
| Learn anything | Input "What do you want to learn today?" + 4 suggestion chips (age-filtered); shows remaining new-journey allowance | `LearnAnythingBar` |
| Skills snapshot | Mini skill map: last 6 skills with mastery rings → "See all skills" | `SkillChip` ×6 |
| Rewards snapshot (side panel on desktop) | Level, XP bar, latest badge | `LevelCard`, `BadgeMini` |
| Allowance | "Questions left today: 4/5" (Explorer/Focus) | `AllowanceMeter` |

**Layout:** xs: stacked in the order above; rewards snapshot sits after Continue; bottom nav. md: 2-col cards. lg/xl: main 8 cols (greeting, continue, up next, learn anything), side 4 cols (goal, level, skills snapshot).
**States:** first run (no journeys: "Pick your first journey" with 6 catalogue tiles by age); returning after 3+ days ("Welcome back" + a 3-question quick review, no guilt copy); offline (only downloaded journeys are enabled; "Needs internet" chips on the rest); allowance 0 (Learn anything disabled with reset time).
**Analytics:** `home_viewed`, `recommendation_clicked {type, position}`.

---

## S-LRN-02 · Learn: catalogue, search, Learn anything (`/app/learn`)
- Search field with typeahead (library topics first, label "Ready lesson"; "Create a new journey" last, labelled "Made with AI", which consumes an allowance).
- Browse: subject tiles (Maths, Science, plus curiosity themes: Space, Body, Money, Nature, India, Technology), class filter (Classes 4–9 pilot), board filter (CBSE / Maharashtra Board), language filter.
- Clarification sheet for ambiguous topics (tap choices, FR-M2 edge case); a broad-topic sheet ("Physics" → 5 starter journeys).
- Blocked topic: a neutral card with suggestions (no scary red).
**Layout:** xs: search on top, subject tiles 2-up; lg: filters left in 3 cols, results in a 9-col grid of 3-up `JourneyCard`.

---

## S-STU-01 · AI Learning Studio: journey (`/app/journey/:id`)
**The signature screen.** Covers FR-M2-01…16, D-004, J1/J4/J5. Focus mode (no primary nav).

| Region | Content | Components |
|---|---|---|
| Journey header | Exit (×, saves), title, subject + class tag, source badge ("Made with AI · reviewed"), language toggle, narration toggle | `JourneyHeader`, `SourceBadge` |
| Step rail | The Journey Ring with 7 labelled segments; current step highlighted; completed steps checked; locked future steps are visible (not clickable until reached, except Understand cards can be revisited) | `JourneyRing` (interactive), `StepRail` |
| Step canvas | **Discover:** hook sentence + illustration. **Understand:** 2–5 explanation cards, swipeable on mobile, paginated "Card 2 of 4" on desktop; key terms highlighted with tap-to-define. **Visualise:** rendered diagram template with a caption and "What to notice" callouts. **Practise:** → S-ACT screens. **Create:** explain-it-back (13+). **Evaluate:** results + mastery change. **Recommend:** next cards | `ExplanationCard`, `KeyTerm`, `DiagramFrame`, `ActivityHost`, `MasteryDelta`, `RecommendationCard` |
| Ask panel | "Ask about this step" with allowance ("4 questions left today"); previous Q&A for this journey only, shown as Q/A cards (not chat bubbles); input max 200 chars; disabled states for 0 allowance or 5–8 (hidden) | `AskPanel`, `QACard`, `AllowanceMeter` |
| Footer | Back · **Next** (primary); "Report a problem" link | `StepNav`, `ReportLink` |

**Layout:** xs: header (sticky, 56px) → linear ring progress bar ("Step 2 of 7 · Understand") → step canvas → sticky footer with Back/Next; Ask is a floating "Ask" pill that opens a bottom sheet (80% height). md: ring at the top (compact), canvas centred max 680, Ask as a right drawer. lg/xl: 3-col: step rail with ring (3 cols) | canvas (6 cols, max 720) | Ask panel (3 cols, collapsible).
**Generating state:** the ring segments pulse in sequence; a skeleton Understand card; status text cycles through real steps ("Finding the best examples…", "Checking the answers…"); after 6s, "Still working, this one's new"; on failure, a fallback card with 3 related ready lessons (FR-M2 AC3).
**States:** resume (opens at the saved step with a "Welcome back to step 4" toast); content unpublished ("This lesson is being improved"); offline (Ask disabled); off-topic Ask → a redirect card "Start a new journey on this?" (no allowance used); blocked → neutral card; safety protocol → the supportive message card with helplines (FR-M7-05), no content.
**A11y:** steps as an ordered list; Next moves focus to the step heading; narration has a visible play/pause; key-term definitions open in an accessible popover.
**Analytics:** `journey_step_viewed`, `followup_asked`, `journey_completed`.

---

## S-ACT-01…05 · Interactive activity screens
Shared frame: `ActivityHost` in focus mode: progress dots (item 3 of 6), the question, the answer area, **Check** (sticky on mobile), Hint (n left), feedback panel, Next. Covers FR-M3-01…08.

| ID | Activity | Interaction | Feedback |
|---|---|---|---|
| S-ACT-01 | **MCQ** | 2–4 option cards (picture cards for Sprout); select → Check | Correct: leaf border, check icon, "+5 XP" chip floats up, explanation. Wrong attempt 1: retry-amber "Try again" + Hint. Wrong attempt 2: correct answer revealed + worked explanation |
| S-ACT-02 | **Matching** | Tap left then right (pairs get a colour + number), or drag; "Undo" | Correct pairs lock in leaf; wrong pairs shake gently and unpair (reduced motion: no shake) |
| S-ACT-03 | **Fill in the blank** | Inline input inside the sentence; numeric keypad for numbers; Devanagari digits accepted | Normalised check; "Did you mean ¾?" for equivalent formats when specified |
| S-ACT-04 | **Flashcards** | Tap to flip; "I knew it" / "Not yet" | No XP; feeds review |
| S-ACT-05 | **Explain it back** (13+) | Text area 20–300 chars with a counter; "Submit for feedback" | Rubric card: score 0–3 as filled dots, "What you got right", "One thing to add"; low confidence → "Practice feedback" label |

**Unverified items** show a "Practice" tag and no XP chip (BR-CNT-3). **Report:** "I think this answer is wrong" in the feedback panel.
**Layout:** xs: full screen, answers stacked, Check pinned bottom; md: centred card 640; lg: card 720 + hint/explanation side panel.
**Timing:** no visible timers (anxiety); time is recorded silently.

---

## S-ACT-06 · Evaluate (journey results)
Score summary ("5 of 6 correct"), a **MasteryDelta** per skill (ring animating from 48 → 66, "Practising"), XP earned, badge unlocked (if any) → **Celebration sheet** (S-RWD-03) → Recommend cards.

---

## S-RWD-01 · Rewards & progress (`/app/rewards`)
Covers FR-M5-01…08, FR-M6-01.
- **Level hero:** level number in the Journey Ring, XP progress to the next level, "How XP works" link (learning-only rules, BR-RWD-1).
- **Weekly goal:** 7-day dots (active days) + goal ring; edit goal.
- **Badges:** a grid of earned badges (colour) and locked ones (outline + how to earn); tap → detail sheet.
- **Milestones timeline:** "Mastered Fractions: comparing · 26 Nov"; journeys completed.
- **Streak** (Focus/Studio only, optional, off by default for under-13s).
- **Adults:** "Hide game elements" toggle.
**Layout:** xs stacked; lg: level hero + goal across the top, badges 8 cols + timeline 4 cols. **No leaderboard anywhere.**

## S-RWD-02 · My skills (`/app/skills`)
- Subject tabs → chapter accordion → skill rows with `MasteryRing`, state label and a "Practise"/"Review" action.
- Map view (Explorer): skills drawn as a path of stepping stones; prerequisite links; mastered = leaf stones.
- Filters: state (Learning / Practising / Mastered / Review). "Explored topics" list for open-topic journeys (no mastery).
**Layout:** xs list; lg: map/list toggle, detail drawer on the right.

## S-RWD-03 · Celebration sheet
A modal sheet (max 480px): the badge or level-up art, a short line ("You mastered Comparing fractions!"), **Continue**. Auto-dismisses after 4s for 13+; tap to dismiss for children. Reduced motion: static. Shown at most once per event.

---

## S-KID-01 · Sprout home (5–8, child mode `/kids/:id`)
- Full-screen, Baloo 2 headings, 28px radius. Kadu (ring companion) greets with audio: "Hi Meera! Pick an adventure."
- **3 large adventure tiles** (illustrated; title read aloud on tap; 56px+ targets).
- **Sticker book** (badges) button; **time meter** as a friendly sun moving across a sky (no countdown numbers).
- No search, no free text, no nav bar. Top-right **parent lock** (requires PIN, long-press 2s to avoid accidental taps).
- Wind-down screen when time is up: "Great learning today! See you tomorrow." with Kadu waving; locks.

## S-KID-02 · Sprout adventure
A picture-led journey: 3–4 narrated cards → tap-MCQ with picture options → matching → stickers. The audio button is on every card; captions shown. Retry is unlimited and gentle; no XP numbers (stars only).

---

## S-PAR-01 · Parent: family overview (`/parent`)
Covers FR-M6-02…04, FR-M7-01, J6.
- **Child cards** (one per child): name, age band, this week: skills mastered, journeys, active time (7-day mini bars), status chips ("Needs help: Fractions", "1 safety flag"), **Open** → S-PAR-02.
- **This week's report** card (the same content as the email) with the next send date.
- **Family & consent:** consent status per child, "Add a child".
- **My learning** shortcut (switch to own learner profile).
**Layout:** xs: child cards stacked (segmented tabs if 3+ children); lg: child list 4 cols + summary 8 cols. **Tone:** honest, no gamified parent UI, no comparisons between siblings (FR-M6-06).

## S-PAR-02 · Parent: child detail (`/parent/child/:id`)
Tabs: **Progress · Activity · Conversations · Controls**.
- **Progress:** skill map summary (mastered / practising / needs help), "Where they're stuck" with suggested journeys and an offline tip, explored topics.
- **Activity:** a daily timeline of journeys (title, duration, result), time per day chart (7/30 days).
- **Conversations:** 9–12: none in the MVP (no AI follow-ups for under-13s, D-012). 13–17: hidden unless conversation review is on; when it's on, a banner says "Your teen is notified that you can see this" **[L]**.
- **Controls:** → S-PAR-03.
- **Safety flags:** a list with explanations (blocked-topic attempts, reports) and next steps.

## S-PAR-03 · Parent: controls
Per child: daily time limit (slider with band range), AI questions per day (stepper within the band cap), new journeys on/off + count, blocked topic categories (toggle list with descriptions), conversation review (teens), weekly email on/off, **withdraw consent / delete profile** (destructive, with a two-step confirmation and a deletion date). Changes apply in ≤ 60s; a toast confirms "Saved. Applies to Aarav's next activity."

## S-PAR-04 · Parent: consent & add child
Steps: consent notice (plain language, in the parent's language, purposes as checkboxes: learning service required; parent reports required; school sharing optional) → verification **[L]** → child details (nickname, birth month/year, language, optional school/class, avatar) → access mode (child mode / PIN login / teen login) → default controls review → done ("Hand the device to Aarav").

---

## S-SCH-01…04 · School dashboard (Phase 2; MVP pilot uses an exported report)
Designed now so the brand and IA are consistent; built in P2 (PRD §12). **It must not look like an ERP:** cards and plain-language insights first, tables second.

| ID | Screen | Key content |
|---|---|---|
| S-SCH-01 | **Teacher home** | Classes as cards (class, students active this week, average mastery on the current chapter, "3 students need help"); "This week" insight strip ("Most of 6B is stuck on equivalent fractions; try the bar-model journey together") |
| S-SCH-02 | **Class view** | Chapter progress heatmap (skills × mastery bands, aggregated), a needs-help list (first name + last initial), assign a journey button, class code + roster |
| S-SCH-03 | **Assignments** | Assign catalogue journeys per chapter with a due date; completion bars |
| S-SCH-04 | **Reports** | Weekly class report (the same as the pilot PDF), pre/post diagnostic results, export CSV/PDF |

**Privacy:** never shows conversation text, time-of-day patterns or safety-case details (BR-SCH-2). **Layout:** lg-first (teachers use laptops/projectors); md supported; xs read-only summaries. A **projector mode** (large type, no student names) is available for class discussion.

---

## Cross-screen states checklist
Every screen spec must define: loading (skeletons, not spinners for > 300ms), empty, error (ERR-01…15), offline, permission-denied, and allowance/limit states, in all three languages, at 360px and 1280px.
