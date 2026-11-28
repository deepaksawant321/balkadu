# BALKADU · Business Blueprint

**Status:** Draft for founder review · **Phase:** 1 (Discovery & validation) · **Date:** 2026-11-28
**Legend:** **[F]** verified fact (source tag → [sources.md](SOURCES.md)) · **[A]** assumption, not yet validated · **[R]** recommendation · **[Q-n]** open question → [08-open-questions.md](../07-execution/OPEN_QUESTIONS.md)
**Confirmed decisions it relies on:** D-001 (all ages from day one), D-002 (new brief replaces business plan v1). See [DECISION_LOG.md](../07-execution/DECISION_LOG.md).

---

## 1. Executive summary

BALKADU can be a real business. But the version described in the brief, "learn anything, any age, free, powered by AI", is **not defensible as stated**. General-purpose AI tutoring is already free or nearly free in India. OpenAI gave a free year of ChatGPT Go to Indian users, and Google gave free AI Pro to students aged 18+ **[F, S8]**. A learner who only wants explanations of a topic already has world-class tools at zero cost.

BALKADU has to win on what general AI chat **does not** do:
1. **A structured path with evidence of learning.** Not just answers, but a journey that checks understanding and records mastery.
2. **Doing, not reading.** Activities, practice and creation, rewarded for learning rather than screen time.
3. **Trust for families and schools.** Age-appropriate content, parental control, DPDP compliance by design, and progress a parent or teacher can see.
4. **Local depth.** Indian syllabi (CBSE and Maharashtra State Board first), Hindi and Marathi with local examples, low-end Android and patchy internet.

**Core strategic recommendation [R]:** Launch all ages, as decided in D-001, but concentrate effort in three ways: geography (**Maharashtra first**, where Marathi is an edge rather than a cost), use case (**structured learning journeys with practice, not open chat**), and channel (**schools and families as the route to learners, rather than paid consumer acquisition**).

## 2. Market opportunity in India

Moved to [MARKET_RESEARCH.md](MARKET_RESEARCH.md).

---

## 3. Target audience segmentation (all ages, per D-001)

The founder's reason for all ages is so BALKADU isn't seen as a kids' app (D-001). Segmentation therefore has to serve brand positioning **and** stay commercially focused.

| Band | Who decides / pays | Core job-to-be-done | Safety & consent | Commercial attractiveness | MVP depth **[R]** |
|---|---|---|---|---|---|
| **Little Learners (5–8)** | Parent | Build foundational literacy and numeracy playfully; parent co-uses | Highest: parental consent, no free-text AI chat, voice and pictures first | Medium (parents pay for early years) **[A]** | Light: guided activities only |
| **Explorers (9–12)** | Parent, school | Understand school topics; make practice fun; curiosity | High: consent, human-reviewed content only (D-012), no social | High (schools + parents) **[A]** | **Deep** (primary focus) |
| **Achievers (13–17)** | Parent, school; teen influences | Board-exam topics, doubts, projects, career curiosity | High: consent still required **[F, S3]** | High but crowded (PW, YouTube, free AI) **[F, S5, S8]** | **Deep** (primary focus) |
| **Adult Learners (18+)** | Self | Skills, languages, personal curiosity, helping their children | Standard | Low to medium. Free AI and Seekho are strong **[F, S8, S11]** | Light: AI Studio journeys; prove the "not a kids' app" positioning |
| *Under 5* | — | — | — | — | **Excluded** [R] (screen-time guidance, extra safety cost) |

**Challenge to the founder [R]:** "All ages" is fine as **positioning**, and it is now a decision (D-001). It becomes dangerous only if it turns into **equal investment** across four bands. Recommended weighting of build and acquisition effort for the first 12 months: **9–12 and 13–17: ~70%**, adults ~20%, 5–8 ~10% **[R]**. Adults are where the "not a kids' app" signal is proven. Students are where the money and the validation are.

**Family as the unit [R]:** One parent account manages child profiles **and** has its own adult learner profile. This creates the all-ages family experience, matches the consent flow DPDP requires, and gives one paying customer several users.

## 4. Product differentiation (summary; detail in [04-competitive-analysis.md](COMPETITIVE_ANALYSIS.md))

BALKADU's defensible position **[R]**:

> *A learning companion that turns any topic into a structured journey: understand it, see it, practise it, make something, prove it. It's safe for children, works in English, Hindi and Marathi, and shows parents and teachers real progress.*

Things BALKADU will **not** compete on: a bigger video library (YouTube, DIKSHA), exam-coaching brand (PhysicsWallah), raw model intelligence (OpenAI, Google), or adult skills content volume (Seekho).

## 5. Free-first monetisation feasibility (detail in [05-revenue-model.md](../06-business/REVENUE_MODEL.md))

- **Feasible only with strict AI cost control.** An unrestricted, chat-style AI tutor at ~20 interactions/day could cost roughly **₹55–450 per learner per month** depending on the model tier **[A, based on S12; prices unconfirmed; see revenue model §3]**. The top of that range is more than most Indian households will pay for the whole product. A library-first free tier with a small AI allowance can be held to around ₹11–13.
- **Free has to mean**: unlimited access to a **library of validated, pre-generated content** (cheap to serve), plus a **small daily AI allowance**. This matches the principle "do not promise unlimited free AI usage" from the brief.
- **"Optional purchases" isn't defined yet** **[Q-3]**. Recommended candidates: a Family Plus plan (yearly), AI credit packs for 13+ and adults, exam/topic packs, and certificates. Targeted advertising aimed at children is **not available** under DPDP **[F, S3]** and is against BALKADU's principles.
- **Schools are the most reliable early revenue** in Indian school EdTech. LEAD shows per-student-per-year B2B pricing works with affordable private schools **[F, S10]**.

## 6. School and institutional opportunity (detail in [05-revenue-model.md](../06-business/REVENUE_MODEL.md) §4)

| Channel | Why it's attractive | Why it's hard | Recommendation |
|---|---|---|---|
| **Affordable private schools (APS)** | Many schools, need to differentiate to parents, per-student pricing proven **[F, S10]** | Price-sensitive; academic-calendar sales cycle; need teacher training | **[R] Primary B2B target from pilot onward**, Maharashtra first |
| Premium private / CBSE schools | Higher price per student | Already have vendors; want integrations | Phase 2+ |
| Government schools / state | Huge scale | Tenders, long cycles, DIKSHA is free and state-backed **[F, S9]** | Phase 3, via CSR/NGO partners |
| Coaching centres / tutors | Fast decisions | Exam-focused, may see BALKADU as a threat | Opportunistic |
| CSR / NGOs | Fund access for low-income learners | Grant-driven, needs proof of outcomes | Phase 2–3, once learning-gain data exists |

**Compliance upside [R]:** The DPDP Rules exempt educational institutions from parts of the child-consent and tracking restrictions for defined purposes **[F, S3]**. If BALKADU is deployed by a school *on the school's behalf*, the consent burden may be lighter. **This needs legal confirmation before we rely on it [Q-7].**

## 7. Child safety and Indian privacy compliance

**Facts [F, S3]:**
- The DPDP Act 2023 and Rules (notified Nov 2025) treat **everyone under 18 as a child**. Processing a child's personal data requires **verifiable parental consent**.
- Data fiduciaries must **not track, monitor the behaviour of, or target advertising at** children (with narrow exemptions).
- Obligations commence in phases. Child-consent provisions appear to apply from around **May 2027**. **Confirm against the Gazette [Q-6].**

**Product rules that follow [R]:**
1. Parent-managed accounts for all under-18s. Teens 13–17 may have their own login, but it stays linked to a consenting parent.
2. Consent and age assurance are in the **MVP**, not a later phase (already implied by D-001).
3. Collect the minimum: first name or nickname, age band, language, school (optional). No photos, no precise location, no contact lists.
4. **"Learning evidence" vs "behavioural monitoring" needs a legal opinion [Q-8].** BALKADU's mastery tracking is educational, but the law restricts behavioural monitoring of children. Design it so it is purpose-limited, visible to parents, and deletable.
5. Children's data is never used for advertising or model training (brief principle; consistent with law).
6. AI safety: strict age-band system policies, input and output moderation, refusal of off-limits topics, no image generation for under-13s in the MVP, and every AI-generated answer key validated before it's used for scoring (brief principle).
7. Adults and children never interact: no chat, comments or public profiles across bands. This also protects the "not a kids' app" positioning without putting children at risk.
8. A grievance officer, a data-deletion flow, a breach response plan, and processor agreements with the AI provider (Gemini) covering no training on BALKADU data.

**[R] Get a legal review before the pilot, not before "launch".** Budget: a one-time privacy counsel engagement. This is the cheapest risk reduction available.

## 8. Technical scalability and long-term competitive advantage

**Scalability [R]** (fully specified in Phase 4):
- **Generate once, serve many.** AI-generated lessons and activities are validated, stored and reused across learners. This turns AI cost from per-learner into per-topic.
- **Provider abstraction.** An AI gateway (prompt templates, schema validation, metering, fallbacks) so Gemini can be swapped or mixed with other providers. Business plan v1 already warned about older Gemini models being deprecated, and pricing shifts between model generations **[F, S12]**.
- **The stated stack can scale.** Next.js PWA, FastAPI, PostgreSQL + pgvector, and Redis queues are sufficient to well beyond 100k learners. The bottleneck will be **AI cost and content quality, not infrastructure** **[A]**.

**Advantages that compound over time [R]** (things large AI companies are unlikely to build for India):
1. **A validated Indian-curriculum content graph**: topics → skills → activities → answer keys, mapped to CBSE and Maharashtra boards, in three languages.
2. **Learning-outcome data**: which activity sequences actually produce mastery, by age band and language. This is the "proprietary learning intelligence" in the brief, and it can only be built with consented, purpose-limited data.
3. **Distribution through schools and parent trust.** Slow to build, hard to copy.
4. **Low-end-device and vernacular excellence.**

## 9. What could make BALKADU commercially unsuccessful (top 8; full list in [07-risk-register.md](../07-execution/RISK_REGISTER.md))

1. **It's "ChatGPT with badges".** If the core experience is chat, learners will use free general AI instead **[F, S8]**.
2. **Spreading too thin across all ages.** Four bands × three languages × seven activity types × syllabus mapping is too much for a solo founder.
3. **AI costs outrun revenue** under a free-first model in a low willingness-to-pay market **[F, S7]**.
4. **The name works against the positioning.** In Hindi and Marathi, "बालक/बाल" means child. Adults may read BALKADU as a kids' brand, which contradicts the reason for D-001 **[A; test in discovery, Q-1]**.
5. **No defined paying customer.** "Optional purchases" is too vague to build a business on **[Q-3]**.
6. **Wrong AI-generated educational content** reaching children. This destroys trust with parents and schools.
7. **A compliance failure** on child consent once DPDP child provisions take effect **[F, S3]**.
8. **Founder bandwidth.** A solo founder doing product, engineering, content, sales and compliance. School sales alone could take most of the available time.

## 10. Phase 1 validation plan (what to prove before Phase 2) **[R]**

| # | Hypothesis | Test | Pass signal (proposed; founder to confirm, Q-2) |
|---|---|---|---|
| H1 | Parents of 9–17-year-olds value structured, safe AI learning over free chatbots | 20 parent interviews (Pune/Mumbai + 1 tier-2 city) | ≥60% name a problem BALKADU solves that free AI doesn't |
| H2 | Adults don't read "BALKADU" as a kids-only brand | Name-first test with 30 adults before showing the product | ≥50% don't associate it with children only |
| H3 | Affordable private schools will pilot | Conversations with 10 schools | ≥2 schools agree to a free term-long pilot |
| H4 | Learners finish a learning journey and come back | Clickable prototype with 30 learners across bands | ≥40% complete a journey; ≥30% return within 7 days |
| H5 | Families will pay something | Pricing test (Van Westendorp + a pre-order) | ≥10% of interviewed parents pre-commit at ₹499–999/year |
| H6 | AI cost per active learner can stay low | Instrumented prototype | < ₹15 per active learner per month on the free tier |

**Note:** The existing `web/` prototype (reels gate) belongs to the superseded direction (D-002). It can be reused for the activity and reward UI patterns, but it does not test H1–H6 as built.
