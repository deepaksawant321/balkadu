# BALKADU · Financial Plan

**Version:** 0.1 · **Date:** 2026-11-29 · **Status:** Draft. Every number is an **assumption [A]** unless sourced; replace placeholders `[…]` with real quotes before decisions.
**Sources:** cost models in [SYSTEM_ARCHITECTURE.md §14](../03-architecture/SYSTEM_ARCHITECTURE.md#14-cost-optimisation) and [AI_ARCHITECTURE.md §13](../05-ai-engine/AI_ARCHITECTURE.md#13-token-and-api-cost-management); revenue model in [REVENUE_MODEL.md](REVENUE_MODEL.md); simplification options in the [2026-11-28 review](../07-execution/reviews/2026-11-28-independent-technical-review.md) (F16, F17).
**Currency:** INR, USD 1 ≈ ₹85 [A].

---

## 1. Key questions this plan must answer
1. How much does the pilot cost per month, and what drives it?
2. How long can BALKADU run before revenue (open question **Q-4**: founder budget and support)?
3. What has to be true for the business to cover its own costs?

## 2. Pilot running costs (monthly)

| Item | As designed (architecture §14) | Simplified per review F16 | Notes |
|---|---|---|---|
| Cloud hosting (Cloud Run, Cloud SQL, load balancer, logging) | ₹14,500–29,000 (USD 170–340) | ₹8,500–17,000 (USD 100–200) [A] | Simplified: no Memorystore, Cloud Run Jobs instead of always-on workers |
| AI (Gemini) | ₹13 × active learners (low model tier) | ₹13 × active learners, lower if F17 call merging lands | 500 active learners ≈ ₹6,500 |
| SMS OTP (DLT gateway) | `[price per SMS]` × logins | same | Rate limits and a daily SMS budget cap this (F2) |
| Email | `[provider plan]` | same | Weekly parent reports |
| Content reviewers (Marathi, Maths/Science), part-time | `[hours × rate]` | same | Needed for reviewed-only content for under-13s (F5) |
| Domain, tools, misc. | `[…]` | same | |
| **Monthly total (excluding people)** | **≈ ₹21,000–36,000 + SMS + reviewers** | **≈ ₹15,000–24,000 + SMS + reviewers** | At 500 active learners |

## 3. One-time costs before pilot

| Item | Estimate | Notes |
|---|---|---|
| Privacy counsel: consent method, notices, retention, school agreements **[L]** | `[counsel quote]` | Blocks the pilot (Q-6, Q-7, Q-8) |
| Security review / penetration test | `[quote]` | SEC-14 |
| Illustration brief (child skins) | `[quote]` | Can be reduced if the MVP uses 2 skins (F27) |
| Pilot syllabus content review (Classes 4–9, Maths + Science, EN + MR) | `[hours × rate]` | Largest content cost |

## 4. Runway

`runway_months = available_funds / (monthly_costs + founder_living_costs)`

| Input | Value |
|---|---|
| Available funds | `[founder to provide, Q-4]` |
| Monthly costs (pilot) | ≈ ₹15,000–36,000 + SMS + reviewers (§2) |
| Founder living costs | `[founder to provide]` |

## 5. Path to covering costs (Year-2 scenario from the revenue model)

| Line | Scenario value [A] |
|---|---|
| Consumer revenue (Family Plus + packs) | ≈ ₹5.0 L / year |
| School licences (15 schools × 350 students × ₹450) | ≈ ₹23.6 L / year |
| **Revenue** | **≈ ₹28.6 L / year** |
| AI cost at the low tier (15,250 learners × ₹13 × 12) | ≈ ₹23.8 L / year |
| Infrastructure, tools, legal | ≈ ₹8–12 L / year |

**Reading:** in this scenario AI cost alone consumes most of the revenue, and schools provide about 80% of it. Three levers decide viability:
1. **AI cost per learner.** Library reuse and fewer calls per generated lesson (F17) must push it well below ₹13.
2. **Paying schools.** Paid conversion after pilots is the main revenue driver.
3. **Free-tier limits.** The daily AI allowance protects margin.

## 6. Decisions needed from the founder
- **Q-4:** available funds, timeline, and willingness to bring in a school-sales partner or a grant/angel.
- **Q-18:** monthly AI and infrastructure budget ceiling (sets the budget caps in `metering.budgets`).
- Approve the review's simplification (F16) for the pilot, which roughly halves fixed hosting cost.
