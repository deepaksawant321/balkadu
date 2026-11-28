# BALKADU · UX Specification

Layouts, navigation architecture and component requirements. Tokens: [design-tokens.json](design-tokens.json) · Screens: [SCREEN_CATALOGUE.md](SCREEN_CATALOGUE.md).

# Part A · Responsive layouts & navigation


**Version:** 0.1 · **Date:** 2026-11-28 · Tokens: [design-tokens.json](design-tokens.json)

---

## 1. Breakpoints and grids

| Name | Range | Columns | Margin | Gutter | Typical device |
|---|---|---|---|---|---|
| `xs` | 0–479 | 4 | 16 | 16 | Budget Android phone (360–412px), the **primary design target** |
| `sm` | 480–767 | 4 | 24 | 16 | Large phones, small tablets in portrait |
| `md` | 768–1023 | 8 | 24 | 24 | Tablets (portrait/landscape), school-lab tablets |
| `lg` | 1024–1279 | 12 | 32 | 24 | Laptops, Chromebooks |
| `xl` | ≥ 1280 | 12 | auto (content max 1200) | 24 | Desktop monitors, classroom projectors |

**Mobile-first rule:** every screen is designed at 360px first. Desktop adds columns and side panels; it never adds features that are missing on mobile.

## 2. App shell by breakpoint

| Element | xs / sm (phone) | md (tablet) | lg / xl (desktop) |
|---|---|---|---|
| Primary navigation (learner) | **Bottom nav**, 4 items, 64px, labels always visible | **Nav rail** 88px, icons + labels | Nav rail 88px + top bar 64px |
| Top bar | 56px: logo mark, page title, profile avatar | 64px | 64px: search ("Learn anything"), allowance meter, profile switcher |
| Content | Single column, cards full width | 8-col grid; 2-up cards | 12-col grid; main 8 cols + side panel 4 cols |
| Studio journey | Steps stacked; ring collapses to a "3/7" progress bar; Ask opens as a bottom sheet | Ring visible at top; Ask as a right drawer (360px) | Ring + step rail left (3 cols), step content centre (6), Ask panel right (3) |
| Activities | Full-screen focus mode (no nav), sticky Check button at the bottom | Centred card max 640px | Centred card max 720px + hint panel |
| Parent dashboard | Child switcher as segmented tabs; stacked cards | 2-up cards | Child list left (3 cols), detail (9 cols) |
| School dashboard (P2) | Read-only summaries (teachers mostly use laptops) | Class list + detail | Class sidebar + data views with horizontally scrollable tables |
| Sprout (5–8) | Full screen, no nav, 3 large tiles stacked | Tiles 3-up | Tiles 3-up, max width 960 |

**Safe areas:** use `env(safe-area-inset-*)` for the bottom nav and sticky buttons. **Orientation:** activities support landscape on tablets; Sprout prefers landscape on tablets and portrait on phones.

## 3. Information architecture

```mermaid
flowchart TD
  subgraph Public
    L[Landing /] --> HW[How it works]
    L --> FF[For families]
    L --> FS[For schools]
    L --> SF[Safety & privacy]
    L --> SI[Sign in / Start learning]
  end
  SI --> AG[Age gate + language]
  AG -->|18+| ON[Onboarding]
  AG -->|under 18| PI[Ask a parent]
  ON --> PS{Profile switcher}
  PS --> LH[Learner home]
  PS --> PD[Parent dashboard]
  PS --> CM[Child mode: Sprout / Explorer]
  subgraph Learner [Learner app: Explorer, Focus, Studio]
    LH --> LE[Learn: catalogue, search, Learn anything]
    LE --> JY[Journey: Studio]
    JY --> AC[Activities]
    AC --> EV[Evaluate + Recommend]
    LH --> SK[My skills]
    LH --> RW[Rewards & progress]
    LH --> ST[Settings / Privacy]
  end
  subgraph Parent
    PD --> CH[Child detail]
    CH --> CT[Controls]
    CH --> CV[Conversations: 9–12, teen opt-in]
    PD --> RP[Weekly reports]
    PD --> FA[Family & consent]
    PD --> ML[My learning: switch to own learner profile]
  end
  subgraph School [School: pilot = exported report; full = P2]
    SD[Teacher home] --> CL[Class]
    CL --> AS[Assignments]
    CL --> SR[Student progress]
    SD --> RE[Reports]
  end
```

### 3.1 Primary destinations

| Role | Destinations (max 4–5) | Notes |
|---|---|---|
| Learner: Explorer, Focus, Studio | **Home · Learn · Skills · Rewards** (+ profile menu: Settings, Privacy, Switch profile, Sign out) | The same IA for all three skins: learners who grow up don't relearn the app |
| Little Learner: Sprout | **Home only** (3 adventure tiles, sticker book) | Exit and switching need the parent PIN |
| Parent | **Family · Reports · Controls** (+ "My learning" switch, Settings) | Parents see their own learner app through the profile switcher |
| Pilot teacher (MVP) | No in-app dashboard; receives the weekly class report (PDF/CSV) | PRD FR-M6-05 |
| Teacher (P2) | **Classes · Assignments · Reports** (+ Students within a class) | |
| School admin (P2) | **Overview · Teachers · Classes · Billing** | |

### 3.2 URL structure (implementation guide)
```
/                         landing
/how-it-works  /families  /schools  /safety
/start                    age gate → signup
/app                      learner home (active profile)
/app/learn                catalogue + search + Learn anything
/app/journey/:journeyId   Studio (step in ?step=)
/app/journey/:id/activity/:itemId
/app/skills               skill map
/app/rewards              rewards & progress
/kids/:profileId          child mode (Sprout/Explorer), PIN-guarded exit
/parent                   family overview
/parent/child/:profileId  child detail (tabs: progress, conversations, controls)
/parent/reports
/school (P2)              teacher home; /school/class/:classId …
/settings, /privacy
```

### 3.3 Profile switching
- The profile switcher (avatar in the top bar) lists: own learner profile, children (if parent), "Add a child".
- Switching **into** a child profile prompts "Hand the device to Aarav?" and starts child mode. Switching **out** requires the parent PIN.
- The active profile's skin is applied at the root (`data-skin="sprout|explorer|focus|studio"`).

## 4. Navigation rules
1. A maximum of 4 primary destinations per role. Everything else lives in the profile menu or in context.
2. **Activities and journeys use focus mode:** primary nav is hidden, there's a clear "×  Exit" (saves progress), and step progress is visible. This is what makes the product a learning space rather than an app you browse.
3. Back behaviour: the browser back moves between journey steps (with history state). Exiting a journey returns to its origin (home, learn or skills).
4. The "Learn anything" entry exists in the top bar (desktop) and on Learn (mobile), not as the home-page hero. This keeps BALKADU from looking like a chatbot.
5. Badges and counters: only the Rewards tab may show a dot (new badge). No notification bell for under-13s.
6. Deep links from parent emails go to `/parent/child/:id?week=…`.


# Part B · Component library requirements


**Version:** 0.1 · **Date:** 2026-11-28
**Target stack:** Next.js + TypeScript + Tailwind (theme generated from [design-tokens.json](design-tokens.json)). Architecture is confirmed in Phase 4. Components are framework-agnostic in spec; prop names are TypeScript-style.

## 0. Conventions (apply to every component)
- **Theming:** read only `--bk-*` CSS variables; skin set by `data-skin` on an ancestor (`sprout | explorer | focus | studio`); dark mode by `data-theme="dark"` or `prefers-color-scheme` (Focus/Studio only).
- **Sizes:** `size?: 'sm' | 'md' | 'lg'` where relevant; Sprout forces ≥ `lg` touch targets (56px).
- **States** to implement and document in Storybook: default, hover, focus-visible, active/pressed, disabled, loading, error, selected (where relevant), RTL not required.
- **A11y:** semantic element first (`button`, `a`, `input`, `fieldset`); visible focus ring (3px marigold, 2px offset); `aria-*` per pattern; no information by colour alone.
- **i18n:** no hard-coded strings; all labels via props/i18n keys; support +40% expansion; `lang` passthrough.
- **Testing:** each component has unit tests (render, a11y with axe), visual regression snapshots at 360/768/1280, and Storybook stories for each skin.
- **Performance:** no component may pull in a heavy dependency (>15 KB gz) without review; animations CSS-first.

## 1. Foundations
| Component | Requirements |
|---|---|
| `ThemeProvider` | Injects CSS variables from tokens; sets `data-skin`, `data-theme`, `lang`; persists theme choice per profile (not per device for children). |
| `Icon` | 24px default, stroke 1.75; `name`, `size`, `label?` (if no label → `aria-hidden`). Lucide-compatible set. |
| `Text` / `Heading` | `as`, `variant` (display…caption); applies Devanagari line-height rule automatically by `lang`. |
| `VisuallyHidden`, `SkipLink`, `LiveRegion` | A11y utilities; `LiveRegion` announces activity feedback. |

## 2. Brand components
| Component | Props | Requirements |
|---|---|---|
| `Logo` | `variant: 'mark'|'wordmark'|'lockup'`, `script: 'latin'|'devanagari'`, `tone: 'ink'|'white'` | SVG; min size 24px mark; clear space = ring stroke × 2. |
| `JourneyRing` | `steps: Step[7]`, `current: number`, `completed: number[]`, `size: 'xs'|'sm'|'md'|'lg'`, `interactive?: boolean`, `pulsing?: boolean`, `onStepSelect?` | SVG with 7 arc segments (gap 4°); states: upcoming (line), current (ink + marigold spark), done (ink fill + check on hover). `interactive` makes segments buttons with labels "Step 2 of 7: Understand, completed". `pulsing` = generating state, disabled under reduced motion. Collapses to `LinearStepProgress` below 480px when `size='lg'` is requested. |
| `Kadu` (companion) | `mood: 'hello'|'think'|'cheer'|'wave'|'calm'`, `size` | Only rendered in Sprout/Explorer skins (throws a dev warning otherwise). Decorative (`aria-hidden`); speech is provided as text alongside. |

## 3. Actions & inputs
| Component | Requirements |
|---|---|
| `Button` | `variant: 'primary'|'secondary'|'ghost'|'danger'|'accent'`; `size`; `loading` (keeps width, spinner + `aria-busy`); `iconStart/iconEnd`; min height 44 (56 Sprout). `danger` not available in learner skins. `accent` (marigold fill, ink text) reserved for celebrations/"Start learning". |
| `IconButton` | Requires `aria-label`; 44×44 min hit area. |
| `LinkButton` | `<a>` styled as button for navigation. |
| `TextField` / `TextArea` | Label always visible (no placeholder-as-label); helper + error text linked via `aria-describedby`; char counter option (`maxLength`); PII warning slot (minors). |
| `OtpInput` | 6 boxes; paste support; `autocomplete="one-time-code"`; numeric keypad; error state; resend countdown slot. |
| `YearPicker` | Scrollable list, no default selection; keyboard type-ahead. |
| `Select`, `Checkbox`, `Radio`, `Switch`, `Slider`, `Stepper` | Native-first; `Slider` shows value + band range; `Stepper` min/max with disabled ends. |
| `Chip` / `FilterChip` | Selectable; `aria-pressed`; used for interests, filters, suggestions. |
| `SearchBar` / `LearnAnythingBar` | Typeahead with grouped results ("Ready lessons" / "Create new journey · Made with AI"); shows `AllowanceMeter`; disabled state with reset time; clarification sheet trigger. |
| `LanguageSwitcher` | Shows each language in its own script (English · हिंदी · मराठी); sets `lang`. |
| `PinPad` | 4–6 digits, masked; lockout messaging; used for child-mode exit. |

## 4. Navigation & layout
| Component | Requirements |
|---|---|
| `AppShell` | Slots: topBar, nav, main, aside; responsive per [02-layout-and-navigation.md](UX_SPECIFICATION.md); `focusMode` hides nav. |
| `TopBar` / `TopBarPublic` | Logo, title/search, `AllowanceMeter`, `ProfileSwitcher`; public variant with marketing links + CTA; collapses to a menu button < 1024px. |
| `NavRail` (md+) / `BottomNav` (xs–sm) | 4 destinations with icon + label; active indicator ink pill; Rewards dot; `aria-current="page"`. |
| `ProfileSwitcher` | Lists profiles with avatar + band; "Add a child"; switching into child mode → confirm dialog; out → `PinPad`. |
| `Tabs` | Roving tabindex; used in parent child detail and school class view. |
| `Sheet` (bottom) / `Drawer` (side) / `Modal` | Focus trap, Esc to close, return focus; bottom sheet drag handle; heights 50/80/100%. |
| `Toast` | Polite live region; auto-dismiss 4s; action slot. |
| `Card` | `variant: 'plain'|'raised'|'interactive'|'highlight'` (highlight = marigold-soft); interactive cards are a single `<a>`/`<button>` with nested text only. |
| `EmptyState`, `Skeleton`, `ErrorState`, `OfflineBanner` | Standard states with illustration slot (skin-dependent). |

## 5. Learning components
| Component | Props | Requirements |
|---|---|---|
| `JourneyCard` | `journey`, `progress?`, `source: 'reviewed'|'ai'`, `offlineAvailable?` | Title, subject/class tags, duration estimate, ring mini, source badge, download icon. |
| `ContinueCard` | `journey`, `stepIndex` | Prominent; ring with progress; "Continue · Step 4 of 7". |
| `RecommendationCard` | `type: 'review'|'practise'|'next'|'curiosity'`, `reason` | Icon per type; "Because…" text required (FR-M4-08). |
| `JourneyHeader` | `title`, `tags`, `source`, `onExit`, `language`, `narration` | Sticky; exit saves progress; overflow menu for report. |
| `StepRail` / `LinearStepProgress` | `steps`, `current` | Desktop vertical list with ring; mobile "Step 2 of 7 · Understand" bar. |
| `ExplanationCard` | `content (rich text)`, `keyTerms[]`, `index`, `total`, `audioSrc?` | Max width 68ch; key terms render `KeyTerm` popovers; swipe on touch; narration button. |
| `KeyTerm` | `term`, `definition` | Inline button with dotted underline → popover (accessible, Esc closes). |
| `DiagramFrame` | `spec: DiagramSpec`, `caption`, `callouts[]` | Renders approved templates (number line, bar model, labelled diagram, flowchart, timeline, comparison table) from JSON; zoom on mobile; text alternative generated from the spec (`figcaption` + long description). |
| `AskPanel` | `allowance`, `qas[]`, `disabled`, `onAsk` | Q/A cards (not bubbles); input 200 chars; states: allowance 0, offline, moderation blocked, off-topic redirect, safety card. Hidden for Sprout. |
| `QACard` | `question`, `answer`, `status` | Answer rendered as plain text/markdown subset (no HTML), "Made with AI" label. |
| `SourceBadge` | `source` | "Made with AI · reviewed" (ink outline) / "Made with AI" (neutral); tooltip explains review. |
| `SafetySupportCard` | `helplines[]`, `language` | Calm design (no red), helplines tappable `tel:` links; used by FR-M7-05. |

## 6. Activity components
| Component | Requirements |
|---|---|
| `ActivityHost` | Shared frame: progress dots, prompt, answer slot, `Check`/`Next` logic, attempts (max 2), hints (max 2), feedback panel, report link, `verified` flag (shows "Practice" tag and suppresses XP when false). Emits `activity_attempted`. Keyboard: Enter = Check/Next. Announces results via `LiveRegion`. |
| `McqOptions` | 2–4 options; radio-group semantics; text or picture options; selected/correct/retry/revealed states. |
| `MatchingBoard` | Tap-to-pair (primary) + drag (enhancement); pair colours + numbers (not colour alone); Undo; max 4 pairs/screen on xs and Sprout. |
| `BlankInput` | Inline input in sentence; numeric mode; normaliser hook; accepts Devanagari digits. |
| `Flashcard` | Flip (button), "I knew it" / "Not yet"; reduced motion = crossfade. |
| `ExplainBack` | Text area with counter (20–300); submit → `RubricFeedback`. |
| `RubricFeedback` | Score as 0–3 filled dots + label, strengths, one improvement, confidence tag. |
| `HintButton` / `HintPanel` | Shows remaining hints; progressive reveal. |
| `FeedbackPanel` | Variants: correct (leaf), retry (amber), revealed (neutral + worked explanation); XP chip slot. |

## 7. Progress & reward components
| Component | Requirements |
|---|---|
| `MasteryRing` | `score 0–100`, `state`; ring fill + icon + label per state (see design system §3.2); sizes xs–lg. |
| `MasteryDelta` | Animates from → to; text "48 → 66 · Practising". |
| `SkillChip` / `SkillRow` / `SkillMap` | Skill with ring; row with action; map (Explorer) as stepping-stone path with prerequisite connectors (SVG + list fallback). |
| `GoalRing` | Weekly goal progress; editable via sheet. |
| `LevelCard` | Level in ring, XP progress bar (tabular numbers), "How XP works". |
| `XpChip` | "+5 XP" marigold chip; float-up animation (static under reduced motion). |
| `BadgeTile` / `BadgeGrid` / `BadgeDetailSheet` | Earned (colour) vs locked (outline + criteria). |
| `CelebrationSheet` | Badge/level art, one line, Continue; dismiss rules per skin; once per event. |
| `StreakIndicator` | Focus/Studio only, optional; freeze state; never loss copy. |
| `AllowanceMeter` | "4/5 questions left today" with mini dots; reset time tooltip; no upsell for minors. |

## 8. Parent & school components
| Component | Requirements |
|---|---|
| `ChildSummaryCard` | Name, band, weekly stats, 7-day time bars, status chips; links to detail. |
| `WeeklyReportCard` | Mirrors the email: highlights, stuck skills, offline tip. |
| `TimeChart` | 7/30-day bars; accessible table fallback. |
| `ControlRow` | Label + description + control (Slider/Stepper/Switch) + band range hint; save feedback. |
| `ConsentPanel` | Purposes with required/optional, notice version, status, withdraw (danger, 2-step). |
| `SafetyFlagList` | Flag type, date, plain explanation, recommended action. |
| `ConversationLog` | Per-journey Q/A list with delete; teen-visibility banner. |
| `ClassCard` (P2) | Class, active students, chapter mastery, needs-help count. |
| `MasteryHeatmap` (P2) | Skills × mastery bands, aggregated counts, colour + number in each cell, horizontal scroll on small screens, table semantics. |
| `NeedsHelpList` (P2) | First name + last initial, skill, suggested action. |
| `AssignJourneyDialog` (P2) | Search catalogue, choose class, due date. |
| `ProjectorMode` (P2) | Large type, hides student names. |

## 9. Delivery checklist (Phase 8 entry criteria)
- [ ] Tokens compiled to CSS variables + Tailwind theme.
- [ ] Storybook with every component × 4 skins × light/dark (where allowed) × EN/HI/MR samples.
- [ ] axe checks pass; keyboard walkthrough recorded for Studio and activities.
- [ ] Visual regression baselines at 360/768/1280.
- [ ] Devanagari rendering verified on a ₹8–10k Android device.
