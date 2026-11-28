# BALKADU · Open Questions

**Date:** 2026-11-28. Answers go into [DECISION_LOG.md](DECISION_LOG.md) as decisions.
**Owner:** F = founder decision · L = legal counsel · R = research/discovery

| ID | Question | Why it matters | Owner | Needed by |
|---|---|---|---|---|
| Q-1 | Does the name "BALKADU" work for adults, given that बालक/बाल means "child"? Is renaming on the table if testing fails? | D-001's reason is to avoid being seen as a kids' app | F + R | Before public launch / branding (Phase 3) |
| Q-2 | What does pilot success look like to you in 90 days? Do you accept the proposed MVP success criteria and the north-star metric (Weekly Mastered Skills)? | Sets what the pilot measures and where effort goes | F | Before Phase 2 |
| Q-3 | Which "optional purchases" are acceptable: Family Plus yearly, AI credit packs, topic/exam packs, certificates? | Defines the consumer revenue model | F | Phase 2 |
| Q-4 | How long can you fund BALKADU solo, and are you open to a co-founder, school-sales partner, contractors or an angel/grant round? | The scenario shows a solo founder can't live on early revenue | F | Phase 1 close |
| Q-5 | Do you accept the 70/20/10 effort weighting (9–17 / adults / 5–8) while keeping all ages live? | Focus without re-opening D-001 | F | Phase 2 |
| Q-6 | What are the exact commencement dates of the DPDP Rules for child consent (appears to be ~May 2027)? | Determines pilot timing and the consent build | L | Before pilot |
| Q-7 | Does the DPDP education-institution exemption cover BALKADU when a school deploys it? What contract structure is needed? | Could simplify consent for school learners | L | Before school pilots |
| Q-8 | Is mastery and evidence tracking for under-18s permitted as "educational" processing, and not prohibited behavioural monitoring? | M4 Learning Intelligence depends on it | L | Before Phase 6 |
| Q-9 | Should BALKADU integrate with APAAR ID or other school identifiers, now or never? | Affects M1 and the data model | F + R | Phase 4 |
| Q-10 | Are weekly parent reports via WhatsApp acceptable (cost, consent, opt-in), or email only at first? | Affects P9 and parent engagement | F | Phase 3 |
| Q-11 | Can NCERT, DIKSHA or state textbook content be reused, and under what licence? | Content strategy and cost | R + L | Phase 2 |
| Q-12 | Which Gemini model(s) and prices are current, and are there India data-residency or no-training terms? | AI cost model and compliance | R | Phase 4 |
| Q-13 | ~~Do you approve Maharashtra-first geography?~~ **Answered 2026-11-28: yes, see D-003.** | Focuses school sales and the language advantage | F | Closed |
| Q-14 | ~~Do you approve the MVP scope, including "journeys, not chat" and the deferred modules?~~ **Answered 2026-11-28: yes, see D-004 and [ROADMAP.md](ROADMAP.md).** | Gate for Phase 2 PRD | F | Closed |
| Q-15 | ~~Should children under 13 be able to type free-text questions to the AI at all in the MVP?~~ **Answered 2026-11-29: no, see D-012.** | Safety vs. the "learn anything" promise | F | Closed |
| Q-16 | Which syllabus boards first: CBSE + Maharashtra SSC, or one only? | Pilot syllabus mapping effort | F + R | Phase 2 |
| Q-17 | Will you hire or contract a native Marathi content reviewer and a subject-matter reviewer for the pilot? | Content validation quality (R04, R11) | F | Phase 5 |
| Q-18 | What is the budget ceiling for AI spend per month during the pilot? | Sets quotas and alerts | F | Phase 4 |
| Q-20 | Who reviews the fixed crisis-support text (EN/HI/MR), confirms the helpline numbers (Tele-MANAS 14416, Childline 1098) and sets the P1 safety-case response time (the code assumes 1 hour)? | FR-M7-05 safety protocol; wrong numbers or wording could harm a learner at risk | F + L + R | Before pilot |
| Q-19 | Which topic categories may parents block? The API uses an assumed MVP list (`family/policy.py` `BLOCKABLE_CATEGORIES`: war and conflict, crime and law, natural disasters, human body and health, religion and mythology, politics and current affairs, scary and supernatural, money and business). | FR-M7-01 / US-M4-03; content must be tagged with the same codes | F + R | Before content tagging for the pilot catalogue |
