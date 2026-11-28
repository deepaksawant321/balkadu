# BALKADU · Revenue Model

**Status:** Draft. **All prices and volumes are assumptions to test in discovery.** · **Date:** 2026-11-28
**Legend:** **[F]** fact · **[A]** assumption · **[R]** recommendation · **[Q-n]** open question
**Founder decision (brief):** free learning, school partnerships and optional purchases. No unlimited free AI.
**Currency assumption [A]:** USD 1 ≈ ₹85.

---

## 1. Principles
1. **Free must be cheap to serve.** Free learning = the validated content library plus a small AI allowance.
2. **Families and schools pay; children are never sold to.** No ads aimed at children (DPDP **[F, S3]** and brief principle). No dark patterns.
3. **Schools first for reliable revenue; consumers for scale and brand.** Per-student school SaaS is proven in India **[F, S10]**. Consumer conversion in Indian learning apps can be very low (Duolingo under 1% **[F, S7]**).
4. **Every AI rupee is metered.** AI cost per active learner is a board-level metric from day one.

## 2. Revenue streams

| # | Stream | Who pays | Proposed price **[A]** | Phase | Notes |
|---|---|---|---|---|---|
| R1 | **Free tier** | — | ₹0 | MVP | Unlimited library journeys and activities; AI follow-ups capped (e.g. 5/day for 13+ and adults; parent-set for children) |
| R2 | **Family Plus (yearly)** | Parent | ₹799–1,199/year (monthly option ₹129–149) | Late MVP / P2 | Up to 4 profiles incl. the parent's own; higher AI allowance; detailed reports; certificates; offline packs. The yearly price matches Indian dislike of subscriptions noted in plan v1 |
| R3 | **AI credit packs** | Adult or parent | ₹49 / ₹99 / ₹199 | P2 | Optional purchase; pay as you go for heavy users; aligns price with cost |
| R4 | **Topic / exam packs** | Parent, teen, adult | ₹99–299 one-time | P2 | Curated, validated deep journeys (e.g. "Class 10 Science: all chapters, Marathi medium") |
| R5 | **Certificates** | Learner / parent | ₹49–149 | P2 | Only after a proctored or evidence-based mastery check; must not be misleading |
| R6 | **School licence** | School | ₹300–800 per student per year | Pilot free → paid in P2 | Teacher dashboard, class journeys, reports for parents. Benchmark: LEAD's AI tutor ~₹2,000/student/year **[F, S10]**; APS annual fees can be as low as ₹8–12k **[F, S10]** |
| R7 | **CSR / NGO programmes** | Corporate CSR, NGOs | Per-programme grants | P2–P3 | Needs learning-gain evidence |
| R8 | **Creator marketplace commission** | Creators / buyers | 20–30% take rate | P3 | Future module; not before P3 |
| R9 | **Sponsored, untargeted learning challenges** | Brands, museums, institutions | Per campaign | P3 | No targeting, no child data shared; reviewed against DPDP |

**[Q-3]** The founder must confirm which "optional purchases" are acceptable. R2–R5 are proposals.
**Note [K]:** App-store billing fees (typically 15–30%) apply once mobile apps exist; web/PWA payments via UPI are cheaper. Confirm current rates in Phase 4.

## 3. AI cost model (the most important number)

**Pricing basis:** Gemini Flash-Lite tier is roughly USD 0.10–0.30 per mn input tokens and USD 0.40–2.50 per mn output tokens; newer Flash models cost much more **[S12; low reliability, confirm on Google's pricing page, Q-12]**. Calculations use **USD 0.25 in / 1.50 out** (low tier) and **USD 1.50 in / 9.00 out** (high tier) as a range.

| Unit | Tokens (assumed) **[A]** | Low tier | High tier |
|---|---|---|---|
| Generate one journey (lesson + diagram spec + 8 questions) | 1.5k in / 2.5k out | ~₹0.35 | ~₹2.10 |
| Validate that journey (second-pass verifier) | 3k in / 0.5k out | ~₹0.13 | ~₹0.77 |
| One follow-up question in context | 2k in / 0.4k out | ~₹0.09 | ~₹0.56 |
| Grade one "explain it back" answer | 1.5k in / 0.3k out | ~₹0.07 | ~₹0.42 |

**Free-tier active learner per month [A]:** 16 journeys (80% served from the cached library, 20% newly generated and validated) + 5 follow-ups/day on 20 days + 10 graded answers:
- **Low tier: ≈ ₹11–13 per active learner per month**
- **High tier: ≈ ₹70–80 per active learner per month**

**An unrestricted chat-style tutor** (20 follow-ups/day, every day, growing context) would cost **≈ ₹55–450 per learner per month** depending on tier. That is why "unlimited free AI" is not viable.

**[R] Guardrails:**
1. Library-first serving (generate once, serve many), with a target library hit rate of ≥80% by pilot end.
2. Use the cheapest model that passes validation for each task. Route only hard tasks to bigger models.
3. Daily allowances per profile. A hard monthly AI budget with alerts.
4. Batch and offline pre-generation of the pilot syllabus (batch pricing is often ~50% cheaper **[S12]**).
5. **Target: < ₹15 AI cost per free active learner per month; < 20% of revenue per paying family.**

## 4. School business model

| Element | Proposal **[A/R]** |
|---|---|
| Target | Affordable private schools in Maharashtra (Pune, Mumbai suburbs, Nashik, Nagpur), English and Marathi medium |
| Offer | Classes 3–10; teacher sets journeys per chapter; students practise at home or in a lab; parent reports; teacher dashboard (P2) |
| Pilot | One free term (3–4 months) for 2–3 schools, with a pre-agreed success metric (learning gain on a pre/post test) |
| Paid | ₹300–800/student/year, billed per academic year; minimum class size |
| Sales motion | Founder-led, plus a referral from the first school's principal; academic year starts ~April–June, so **decisions are made Jan–Apr** **[A]**. Missing that window costs a year |
| Compliance | Possible DPDP education exemption when acting for the school **[F, S3]**; data processing agreement with each school **[Q-7]** |

## 5. Illustrative scenario (Year 2, end of FY2028) [A]

| Line | Assumption | Annual |
|---|---|---|
| Consumer free active learners | 10,000 avg monthly active | — |
| Family Plus | 4% of active families pay → ~300 families × ₹999 | ₹3.0 L |
| Packs and credits | ~₹20 per active learner per year | ₹2.0 L |
| School licences | 15 schools × 350 students × ₹450 | ₹23.6 L |
| **Revenue** | | **≈ ₹28.6 L** |
| AI cost | (10k consumer + 5.25k school) × ₹13 × 12 | ≈ ₹23.8 L |
| Infra, tools, legal, misc | — | ≈ ₹8–12 L |

**What the scenario shows [R]:**
- **Schools provide ~80% of revenue** in a realistic early scenario.
- **At the low AI tier, AI cost alone almost equals revenue.** At the high tier, the business loses money on every learner. AI cost discipline is existential.
- A solo founder cannot live on this. **BALKADU needs either (a) a co-founder or sales partner for schools, (b) a modest grant or angel round, or (c) a slower part-time path.** **[Q-4]**

## 6. What would make the revenue model fail
- Consumers treat BALKADU as "free AI" and never convert (→ make the parent report and Family Plus visibly valuable).
- Schools pilot but don't pay (→ agree paid terms *before* the pilot starts, conditional on hitting the metric).
- The AI model price rises or the cheap model is deprecated (→ provider abstraction, multi-provider routing).
- Payments by minors (→ all purchases need a parent's approval).
