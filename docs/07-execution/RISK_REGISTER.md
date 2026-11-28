# BALKADU · Risk Register

**Status:** Living document · **Date:** 2026-11-28 · **Owner:** Founder (all, until the team grows)
Likelihood (L) and Impact (I): 1 (low) – 5 (high). **Score = L × I.** Review every phase gate.

| ID | Risk | Category | L | I | Score | Mitigation | Early warning signal |
|---|---|---|---|---|---|---|---|
| R01 | BALKADU is perceived as "ChatGPT with badges"; learners use free AI instead **[F, S8]** | Market | 4 | 5 | **20** | Journeys-not-chat design; mastery evidence; parent and teacher view; test H1 | Interviewees say "I'd just ask ChatGPT" |
| R02 | AI cost per learner exceeds revenue under free-first | Financial | 4 | 5 | **20** | Library-first serving, cheap-model routing, quotas, monthly budget cap; target < ₹15/learner | Library hit rate < 60%; cost/learner > ₹20 |
| R03 | Spreading too thin across all ages, languages and activity types (solo founder) | Execution | 5 | 4 | **20** | 70/20/10 effort weighting; reduced MVP; strict out-of-scope list | Phase timelines slip > 30% |
| R04 | AI-generated wrong answers or explanations reach children | Trust / quality | 4 | 5 | **20** | Validation pipeline, recomputation for maths, human review of pilot syllabus, confidence thresholds, report button | Sampled error rate > 1% |
| R05 | Non-compliance with DPDP child provisions (consent, tracking, ads) **[F, S3]** | Legal | 3 | 5 | **15** | Consent in MVP, data minimisation, legal review before pilot, DPA with AI provider and schools | Legal review identifies gaps; regulator guidance changes |
| R06 | Learning evidence is classed as "behavioural monitoring" of children | Legal | 3 | 4 | 12 | Purpose limitation, parent visibility, legal opinion (Q-8), education exemption via schools | Counsel advises restriction |
| R07 | The name "BALKADU" signals "kids' app" to adults, contradicting D-001 | Brand | 3 | 4 | 12 | Name-first test with adults (H2); grown-up visual identity; descriptor tagline; rename option before public launch | < 50% of adults pass the name test |
| R08 | Low consumer willingness to pay **[F, S7]** | Financial | 4 | 4 | **16** | Schools as primary revenue; yearly family plan; pre-order tests | < 5% pre-commit in pricing test |
| R09 | School sales cycle too slow for a solo founder; miss the Jan–Apr window | Commercial | 4 | 4 | **16** | Start conversations Jan 2027; principal referrals; consider a sales partner | 0 pilot commitments by end of Feb 2027 |
| R10 | Gemini price changes, model deprecation or outage **[S12]** | Technical / vendor | 3 | 4 | 12 | Provider abstraction, multi-provider fallback, cached library survives outages | Deprecation notices; > 20% price change |
| R11 | Marathi (and Hindi) AI output quality is poor or unnatural | Quality | 3 | 4 | 12 | Native reviewer for pilot content; glossary; prefer reviewed library over live generation | Reviewer rejection rate > 15% |
| R12 | A child encounters unsafe content or contact | Safety | 2 | 5 | 10 | No cross-age social features; moderation; age-band policies; incident response | Any moderation escape |
| R13 | Big tech launches a learning mode with parental controls in India | Competitive | 3 | 4 | 12 | Indian syllabus depth, school channel, Marathi/Hindi quality, outcome data | Announcements from OpenAI/Google |
| R14 | Founder burnout / single point of failure | Execution | 4 | 5 | **20** | Phase gates, scope discipline, co-founder or contractor search (Q-4), documentation-first | Missed weekly goals for 3+ weeks |
| R15 | Capital scarcity: EdTech funding collapse **[F, S2]** | Financial | 4 | 3 | 12 | Capital-efficient plan; grants/CSR; revenue from schools early | Runway < 6 months |
| R16 | Gamification drives screen time rather than learning (brief anti-goal) | Product ethics | 3 | 3 | 9 | Reward mastery, not minutes; time limits; no infinite feeds | Avg session time up while mastery gain is flat |
| R17 | Content licensing issues (NCERT, DIKSHA, textbooks) | Legal | 2 | 3 | 6 | Original or AI-generated content mapped to syllabus; confirm licences (Q-11) | Takedown requests |
| R18 | Low-end device and bandwidth performance problems **[F, S13]** | Technical | 3 | 3 | 9 | PWA performance budget, offline caching of journeys, test on ₹8k Android phones | Load time > 3s on 4G |
| R19 | Data breach involving children's data | Security | 2 | 5 | 10 | Encryption, least privilege, security review (Phase 9), breach response plan per DPDP | Security scan findings |
| R20 | The superseded prototype causes confusion or is built on prematurely | Process | 2 | 2 | 4 | Mark it superseded (D-002); architecture decision in Phase 4 | — |

## Top 6 to watch (score ≥ 16)
R01, R02, R03, R04, R14 (all 20), then R08 and R09 (16).
