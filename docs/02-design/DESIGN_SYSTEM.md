# BALKADU · Design System ("Journey")

**Version:** 0.1 · **Date:** 2026-11-28 · **Phase:** 3 (UX/UI system)
**Tokens:** [design-tokens.json](design-tokens.json) is the single source of truth. CSS variables use the `--bk-` prefix.
**Visual mockups:** [BALKADU Web App Design canvas](https://claude.ai/artifact/48j7gMy9iECHVMKVPMJD82)
**Inputs:** [PRODUCT_REQUIREMENTS.md](../01-product/PRODUCT_REQUIREMENTS.md) §3–§4 (users, age bands), D-001 ("not a kids' app"), D-004 ("journeys, not chat").

---

## 1. Design intent

| BALKADU should feel | How the system delivers it |
|---|---|
| **Modern & premium** | A warm paper background, a deep ink brand colour, generous whitespace, editorial headings, restrained colour (one accent). No gradient washes or clip-art. |
| **Friendly** | Rounded geometry, a marigold accent, encouraging copy, a companion character for children only. |
| **Intelligent** | Visible structure: the journey ring, skill maps, "why this is recommended", honest data. AI shows up as *structure*, not as a chat bubble. |
| **Engaging** | Progress you can feel (ring segments filling, skills turning green), short celebratory moments, tactile activities. |

**It must not look like:**
- **School ERP:** no dense left menus with 15 items, no grey data grids as the main view, no "portal" chrome.
- **A generic chatbot:** no empty prompt box as the hero, no message-bubble timeline as the main surface.
- **A social media clone:** no feeds, likes, follower counts, stories or infinite scroll. No other people's faces.

## 2. Brand foundations

### 2.1 Signature element: the Journey Ring
The core learning loop (Discover → Understand → Visualise → Practise → Create → Evaluate → Recommend) is drawn as a **7-segment ring**. It is the brand's one recurring motif:
- **Logo mark:** the ring, with a marigold "spark" at the Discover segment.
- **Journey progress:** in the Studio, segments fill as the learner moves through the steps.
- **Companion character (5–12 only):** the ring gains two eyes and becomes "Kadu", the learning buddy. Adults and teens never see the character, but they see the same ring. One brand, adapted by age.
- **Loading and AI-thinking state:** segments pulse in sequence (static under reduced motion).

### 2.2 Wordmark
Lowercase **balkadu** in Anek Latin ExtraBold, tracking −1%, preceded by the ring mark. The Devanagari lockup (बालकडू) uses Anek Devanagari. **[Q-1]** If the name changes, the ring carries the identity.

### 2.3 Voice and tone
| Audience | Tone | Example ("you got it wrong") |
|---|---|---|
| Sprout 5–8 | Warm, simple, playful | "Almost! Let's try once more." |
| Explorer 9–12 | Encouraging, curious | "Close! Check the bottom number again." |
| Focus 13–17 | Respectful, direct | "Not quite. Compare the denominators first." |
| Studio 18+ | Clear, professional | "Incorrect. Hint: compare denominators." |
| Parent | Honest, reassuring, specific | "Aarav mastered 3 skills this week. Fractions need a little more practice." |

Rules: never shame or use guilt ("You'll lose your streak!"); never mention cost to children; no exclamation marks in parent or school copy; Hindi and Marathi copy is written natively, not literally translated.

## 3. Colour

### 3.1 Palette (light)
| Token | Hex | Use |
|---|---|---|
| `brand.ink` | #1F2A6B | Primary actions, links, active nav, ring |
| `brand.ink-strong` | #141A47 | Hover, dark hero bands |
| `brand.ink-soft` | #E8EAF7 | Selected states, chips |
| `brand.marigold` | #F4A623 | Accent fills: XP, highlights, ring spark. **Never as text on light** |
| `brand.marigold-text` | #8F5400 | Marigold-family text/icons on light |
| `brand.marigold-soft` | #FFF1D6 | Accent backgrounds |
| `neutral.paper` | #FAF8F4 | App background |
| `neutral.surface` | #FFFFFF | Cards |
| `neutral.surface-2` | #F3F0EA | Inputs, sunken areas |
| `neutral.line` | #E4DFD5 | Borders, dividers |
| `neutral.text` / `text-muted` / `text-faint` | #1A1D2E / #565B70 / #64687C | Text hierarchy (all ≥ 4.5:1 on paper) |
| `feedback.success` | #1A7650 | Correct, mastered |
| `feedback.retry` | #9A5B00 | "Try again" for learners (a wrong answer is not an error) |
| `feedback.danger` | #B4323A | System errors, destructive actions (adult/parent UI only) |
| `feedback.info` | #2366B0 | Info, practising |

### 3.2 Mastery colours (never colour alone)
| State | Fill | Also shown by |
|---|---|---|
| Not started | outline #C9C2B4 | dashed ring, "Not started" |
| Learning | #F4A623 | ¼ ring, "Learning" |
| Practising | #2366B0 | ¾ ring, "Practising" |
| Mastered | #1A7650 | full ring + check, "Mastered" |
| Fading | #8A8FA3 | clock icon, "Review" |

The states also differ in lightness, so they stay distinguishable for colour-blind users and in greyscale.

### 3.3 Dark mode
Supported for the Studio and Focus skins (adults, parents, teens, teachers) via `prefers-color-scheme` and a manual toggle. Sprout and Explorer stay light in the MVP. Dark tokens are in `color.dark`.

### 3.4 Colour rules
1. One accent per screen region: marigold marks *the* thing that matters (XP gained, the primary next step).
2. Ink is the action colour. Each view has a single primary ink button.
3. Red is never used for a child's wrong answer. Use `retry` (warm amber) with an icon and text.
4. Body text contrast is ≥ 4.5:1; large text and UI boundaries are ≥ 3:1.

## 4. Typography

| Role | Family | Why |
|---|---|---|
| Display / headings (Studio, Focus, parents, schools) | **Anek Latin + Anek Devanagari** | One design family across Latin and Devanagari; modern and slightly characterful; variable width |
| Body / UI (all skins) | **Mukta** (Latin + Devanagari) | Highly legible on low-end Android; designed for Devanagari |
| Playful headings (Sprout, Explorer) | **Baloo 2** | Friendly, rounded, full Devanagari support |
| Code (P2) | JetBrains Mono | Code activities |

**Type scale (Studio):** display 56/60 · h1 40/48 · h2 30/38 · h3 22/30 · h4 18/26 · body-lg 18/28 · body 16/26 · small 14/22 · caption 12/18.
- Explorer multiplies sizes by 1.125 and Sprout by 1.25 (Sprout body = 20px; nothing smaller than 16px).
- **Devanagari:** `:lang(hi), :lang(mr)` uses line-height × 1.15 and never letter-spacing; avoid all-caps labels (Devanagari has no case, so labels rely on weight and size).
- Numbers: tabular figures in dashboards and XP counters.
- Headings use `text-wrap: balance`; body uses a measure of 60–72ch.
- Font loading: `font-display: swap`; subset to Latin + Devanagari; preload body regular and display semibold only (performance budget, NFR-01).

## 5. Space, shape, elevation, motion
- **Spacing:** a 4px base scale (4, 8, 12, 16, 20, 24, 32, 40, 48, 64, 96). Card padding is 24px desktop / 16px mobile; Sprout is 24px everywhere.
- **Radius by skin:** Studio and Focus 14px · Explorer 20px · Sprout 28px · pills 999px.
- **Elevation:** three soft, ink-tinted shadows. Cards default to a 1px line border with no shadow; shadow-2 is for hover and floating elements; shadow-3 is for modals and the celebration sheet.
- **Motion:** 150ms (micro), 250ms (standard), 400ms (sheets), 900ms (celebration). Durations shorten on low-end devices. `prefers-reduced-motion` replaces movement with fades, or with static states.
- **Celebration:** at most one per milestone; it can always be dismissed; it never blocks for more than 2 seconds.

## 6. Iconography and illustration
- **Icons:** 24px, 1.75px stroke, rounded joins (Lucide-compatible set), each with a text label in navigation. Icon-only buttons need an `aria-label`.
- **Illustration:** flat shapes in ink, marigold and leaf on paper; Indian everyday contexts (bhakri, auto-rickshaws, monsoon, kites, markets); people are diverse and non-stereotyped. Density: high in Sprout, medium in Explorer, low in Focus, none to minimal in Studio.
- **Diagrams** (Visualise step) use the same palette: ink lines, marigold highlight, leaf for "result". Template set: number line, bar model, labelled diagram, flowchart, timeline, comparison table (PRD FR-M2-15).
- **No emoji** in the UI chrome; no stock photos of children.

## 7. Age skins (one brand, four experiences)

All skins share tokens, components and information architecture. A skin changes only **density, radius, type scale, illustration level, companion visibility and copy tone**.

| Skin | Bands | Look | Navigation | Companion | Notes |
|---|---|---|---|---|---|
| **Sprout** | 5–8 | Large tiles (≥ 56px targets), Baloo 2 headings, 28px radius, rich illustration, audio buttons everywhere | None: one home with 3 adventure tiles; parent-PIN exit | Kadu guides and narrates | No free text; picture answers |
| **Explorer** | 9–12 | Playful-modern, 20px radius, progress maps, medium illustration | Bottom nav (mobile) / rail (desktop): Home, Learn, Skills, Rewards | Kadu appears on celebrations and empty states | Journey-scoped "Ask" with visible allowance |
| **Focus** | 13–17 | Clean and modern, 14px radius, minimal illustration, optional dark mode | Same four destinations | None (ring only) | Transparency panel: "What my parent sees" |
| **Studio** | 18+, parents, teachers | Premium editorial, 14px radius, dark mode, can hide gamification | Learner: same four · Parent: Family, Reports, Controls · School: Classes, Assignments, Reports | None | Landing page and marketing also use Studio, which delivers D-001 |

## 8. Accessibility (WCAG 2.1 AA, NFR-10)
- Contrast pairs are pre-checked in tokens. Focus ring: 3px marigold outline + 2px offset on all interactive elements.
- Every drag interaction has tap and keyboard alternatives. Targets ≥ 44px (≥ 56px in Sprout).
- Audio has captions or a transcript; auto-play only in Sprout, once, with replay; respects the data-saver setting.
- Screen readers get journey steps as an ordered list with "Step 3 of 7: Visualise". Activities announce correctness through a live region.
- Language switching sets `lang` on `<html>`. Mixed-language content is tagged per element.

## 9. Localisation
- Allow +40% text expansion for Hindi and Marathi in buttons and chips. No fixed-width text containers.
- Numbers: Western digits by default; a user setting for Devanagari digits; Indian grouping (1,00,000).
- Dates: "28 Nov 2026" (EN) / "२८ नोव्हें. २०२६" (MR) via Intl.
- Each screen spec lists its copy in EN. HI and MR are produced in Phase 8 with native review.
