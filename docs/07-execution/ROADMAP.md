# BALKADU · Roadmap

Current build status: [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md). Decisions: [DECISION_LOG.md](DECISION_LOG.md).

# Part A · MVP plan


**Status:** Proposed. Needs founder approval (proposed as D-003 and D-004) · **Date:** 2026-11-28
**Legend:** **[F]** fact · **[A]** assumption · **[R]** recommendation · **[Q-n]** open question
**Constraints (brief):** solo founder, AI-assisted development, lean budget, all ages from day one (D-001), initial scope AI Learning + Activities + Rewards, no coding until Phases 2–7 are approved.

---

## 1. MVP goal
Prove, with 300–500 real learners across all four age bands in Maharashtra, that BALKADU:
1. produces **measurable learning** (pre/post mastery gain),
2. gets learners to **come back** without screen-time tricks,
3. is **trusted by parents and at least 2 schools**, and
4. can run at **< ₹15 AI cost per active learner per month**.

It is **not** trying to prove scale, virality or the Future modules.

## 2. Recommended shape: "Journeys, not chat" [R]

| Decision | Recommendation | Why |
|---|---|---|
| Platform | Responsive web/PWA (Next.js) + FastAPI, per brief | Fastest for a solo founder; Flutter later |
| Geography | **Maharashtra first** (Pune and Mumbai metro + 1 tier-2 city) **[R, proposed D-003]** | Marathi becomes an advantage; school relationships are local; supports the founder's languages |
| Languages | English, Hindi, Marathi UI. Content: English + Marathi validated for the pilot syllabus; Hindi via AI with a lighter review **[R]** | Three fully reviewed content languages is too much review work for a solo founder |
| Age bands | All four bands live (D-001); depth weighted to 9–17 | Respects D-001; focuses validation effort |
| Content scope | **Curated pilot syllabus**: Maths + Science for Classes 4–9 (CBSE + Maharashtra SSC overlap) **plus open "learn any topic"** journeys generated within safety rules | Validated answer keys are possible for a bounded syllabus; open topics keep the "learn anything" promise |
| Core interaction | Journey cards (structured lessons) with a limited follow-up chat inside a journey | Differentiates from free AI chat |
| Activities | MCQ, matching, fill-in, flashcards, "explain it back" (13+) | Validatable and cheap; drawing and speaking in P2 |
| Rewards | XP, levels, ~15 badges, weekly goals | Brief scope; no time-based rewards |
| Intelligence | Skill map for the pilot syllabus, evidence log, mastery score, rule-based "next up" | Enough to test the learning loop |
| Dashboards | Learner + parent (web + weekly email) | Parents are the buyer and the gatekeeper for consent |
| Safety | Consent flow, age policies, moderation, parent controls, AI allowance | Legal requirement for under-18s **[F, S3]** |
| Schools | Manual pilot support (teacher gets a class code + a weekly report export); no teacher dashboard yet | Validate demand before building the school product |
| Payments | **Not in MVP build.** Test willingness to pay with pre-orders (payment link) | Saves build time; still tests H5 |

## 3. MVP in scope (by module; see [03-module-catalogue.md](../01-product/MODULE_CATALOGUE.md))
- **M1:** Parent/adult signup (OTP/email), child and teen profiles, consent, language, deletion.
- **M2:** Topic discovery, journey generation (structured JSON), library-first serving, follow-ups within the allowance.
- **M3:** 5 activity types with validated keys.
- **M4 v0:** Skill map, evidence, mastery, rule-based recommendations.
- **M5:** XP, levels, badges, weekly goal.
- **M6:** Learner and parent views, weekly email.
- **M7:** Consent, AI allowance, topic restrictions, conversation visibility for under-13s, report button.
- **Platform:** P1 AI gateway, P2 validation, P3 safety, P4 library, P5 metering, P6 i18n, P7 minimal analytics, P8 minimal admin, P9 email.

## 4. Explicitly out of MVP
Reels, news, creators, marketplace, social features, leaderboards across strangers, teacher dashboard, payments integration, native mobile app, drawing/speaking/coding/simulations, voice tutor, photo upload for under-13s, more Indian languages, full knowledge graph, ML recommendations.

## 5. Indicative timeline (solo, AI-assisted) [A]

| Weeks (from Phase 1 approval) | Work |
|---|---|
| 1–4 | **Discovery fieldwork**: 20 parent, 10 school, 30 adult name/positioning interviews; competitor teardowns; legal consult |
| 3–8 | Phases 2–7 docs: PRD, UX system, architecture, schema, AI engine spec, API design (can overlap with fieldwork) |
| 6–8 | Clickable prototype of the journey loop (Figma or a throwaway spike) tested with 15 learners |
| 9–18 | MVP build (Phase 8) |
| 17–19 | Testing, security and privacy review (Phase 9) |
| 20–32 | Pilot: 2–3 schools for one term + 200–300 consumer learners |

**Timing risk:** The DPDP child-consent provisions appear to apply from ~May 2027 **[F, S3, confirm Q-6]**, and Indian school-year decisions happen ~Jan–Apr **[A]**. The pilot should start **with consent fully built**, and school conversations should start in **January 2027**.

## 6. MVP success criteria (proposed; founder to confirm, Q-2)

| Metric | Target |
|---|---|
| Journey completion rate | ≥ 40% |
| D7 return (learners) | ≥ 30% |
| D30 return | ≥ 15% |
| Mastery gain (pre/post on pilot syllabus) | ≥ 15 percentage points |
| Parent report open rate | ≥ 50% |
| Parents willing to pay (pre-order) | ≥ 10% of engaged families |
| School pilots converting to paid | ≥ 1 of 2–3 |
| AI cost per active learner per month | < ₹15 |
| Safety incidents reaching a child | 0 critical |
| Validated content error rate (sampled) | < 1% |

## 7. Recommendation on the existing `web/` prototype [R]
Keep it in the repository as **reference** (activity components, reward UI, speech helper), and label it superseded per D-002. Decide in Phase 4 (architecture) whether to evolve it or start a clean app. Don't build on it before the architecture and UX phases are approved.


# Part B · Three-year growth strategy


**Status:** Draft. Targets are **assumptions** to revisit at each phase gate · **Date:** 2026-11-28
**Legend:** **[F]** fact · **[A]** assumption · **[R]** recommendation

---

## Guiding logic [R]
1. **Prove learning, then trust, then revenue, then scale.** In that order.
2. **Go deep before wide.** Win one state (Maharashtra), one channel (affordable private schools + families), and one experience (journeys), then replicate.
3. **Every expansion is gated by evidence**, not by the calendar.
4. **Build the moat as a by-product:** a validated content graph, outcome data, school relationships.

---

## Year 1 · Validate (Dec 2026 – Dec 2027)

| Quarter | Focus | Key outcomes **[A]** |
|---|---|---|
| Q1 (Dec–Feb) | Discovery fieldwork; Phases 2–7 docs; legal review; school conversations from January | 60+ interviews; 2–3 school pilot LOIs; approved PRD, UX, architecture, schema |
| Q2 (Mar–May) | MVP build (Phase 8); content library for the pilot syllabus | MVP ready with consent fully built ahead of DPDP child provisions (~May 2027, **[S3]**, confirm) |
| Q3 (Jun–Aug) | Pilot: 2–3 schools (new academic year) + 200–300 consumer learners | Learning gain, retention, cost per learner and willingness-to-pay data |
| Q4 (Sep–Dec) | Iterate; first paid school; Family Plus beta (payments) | **Go/no-go for Year 2** |

**End of Year 1 targets [A]:** 1,000–2,000 active learners · 3–5 schools (≥1 paid) · ≥15 pp mastery gain · AI cost < ₹15/active learner · first ₹2–5 L revenue.
**Team [R]:** Founder + part-time content reviewers (Marathi, Maths/Science) + legal counsel on retainer. Look for a school-sales co-founder or partner.

## Year 2 · Grow in Maharashtra (2028)

| Theme | Moves |
|---|---|
| Schools | Teacher dashboard and class journeys (M6 P2); 15–30 paying APS; principal referral programme; NGO/CSR pilot with learning-gain evidence |
| Product | Speaking and drawing activities, spaced repetition, knowledge graph v1 (pgvector), voice tutor for 9+, offline packs |
| Consumer | Family Plus, topic packs, certificates; parent-community marketing (WhatsApp groups, school events); content marketing in Marathi and Hindi |
| Mobile | **Flutter app** (per brief) once the web loop is proven; Android first |
| Intelligence | Aggregate, de-identified outcome analytics: which sequences produce mastery |
| Adults | Strengthen "learn with your child" and skills journeys to reinforce all-ages positioning |

**End of Year 2 targets [A]:** 10,000–20,000 monthly active learners · 15–30 paid schools · ₹25–50 L annual revenue · AI cost < 20% of revenue · grant or angel funding if needed.
**Team [R]:** 3–6 people (engineering, content and pedagogy, school success).

## Year 3 · Expand beyond Maharashtra and become a platform (2029)

| Theme | Moves |
|---|---|
| Geography | Next 2 states with a strong state-board need (e.g. Hindi-belt states using the Hindi foundation) **[R]**; add 1–2 languages based on demand |
| Platform | Verified teacher-creators (Future module), journey marketplace (pilot), school SSO and integrations |
| B2G / CSR | State or district programmes via NGO partners, offline-first edition |
| Intelligence | Proprietary recommendation models trained on consented, de-identified aggregate data (never on child data for ads, and not by default for model training, per the brief) |
| Global readiness | Assess one diaspora or emerging market (e.g. Indian-language learners abroad), only if India unit economics are positive |
| Future modules | Educational reels and news **only** if evidence shows they support learning outcomes (D-002) |

**End of Year 3 targets [A]:** 75,000–150,000 monthly active learners · 100+ paid schools · ₹2–4 cr annual revenue · positive contribution margin · Series A optional, not required.

## Gates between years [R]

| Gate | Must be true to proceed |
|---|---|
| Year 1 → Year 2 | Mastery gain ≥ 15 pp · D30 ≥ 15% · ≥1 paid school · AI cost < ₹15 · zero critical safety incidents · legal compliance confirmed |
| Year 2 → Year 3 | ≥ 15 paid schools with ≥ 70% renewal · consumer paid conversion ≥ 3% · contribution margin positive in Maharashtra |

## What changes the strategy (pivot triggers) [R]
- **Schools won't pay but families will:** shift to a family-first D2C model, with schools as distribution only.
- **Families won't pay but schools will:** become a B2B school-first company; the consumer app becomes the free, brand-building layer.
- **Learning gains don't appear:** stop growth spending; fix pedagogy before anything else.
- **Big tech launches an Indian learning mode:** double down on schools, Marathi and Hindi depth, and outcome data; consider partnering.
