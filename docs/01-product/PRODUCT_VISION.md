# BALKADU · Product Vision

**Status:** Draft for founder review · **Date:** 2026-11-28
**Legend:** **[F]** fact · **[A]** assumption · **[R]** recommendation · **[Q-n]** open question

---

## 1. Vision
**Learn Anything. Discover Everything. Grow Every Day.** (founder-confirmed)

## 2. Mission (proposed) [R]
Give every learner in India, of any age and in their own language, a trustworthy learning companion. It turns curiosity into real understanding through doing, and it shows progress honestly to the learner, their family and their teachers.

## 3. Positioning statement (proposed) [R]
**For** families, students and lifelong learners in India
**who** want to actually learn and not just get answers,
**BALKADU is** an AI learning companion
**that** turns any topic into a guided journey (understand, see, practise, create, prove) in English, Hindi or Marathi.
**Unlike** free AI chatbots, video platforms or exam-coaching apps,
**BALKADU** checks real understanding, rewards learning rather than screen time, and is safe for children by design.

## 4. Who it serves (per D-001; detail in [01-business-strategy.md §3](../00-business-strategy/BUSINESS_BLUEPRINT.md))
- **Little Learners 5–8:** guided play, with a parent present.
- **Explorers 9–12:** curiosity and school topics, made playful. *(Primary focus.)*
- **Achievers 13–17:** school and board topics, projects, doubts. *(Primary focus.)*
- **Adult Learners 18+:** skills, languages, curiosity, and learning alongside their children.
- **Parents:** consent, control and progress visibility. They are the buyer for under-18s.
- **Teachers and schools:** a channel and a paying customer (pilot from Phase 1, product from Phase 2).

## 5. Brand and experience principles [R]
1. **Grown-up front door, age-adapted inside.** The landing page and first screen read as an all-ages learning brand: clean, confident, not cartoonish. Playful skins appear only inside the 5–12 experiences. This directly serves D-001's reason.
2. **A companion, not a chatbot.** The default interaction is a *journey card* (a structured lesson with steps), not an empty chat box. Free-form questions exist, but inside a journey and within an allowance.
3. **Do more than you read.** Every journey ends in practice and evidence: a quiz, a matching task, explaining in your own words, or a small creation.
4. **Reward learning, never screen time.** XP comes from mastery and effort, not minutes or streak anxiety. No infinite feeds.
5. **Honest progress.** Show what is mastered, what is shaky and what's next. Never inflate.
6. **Safe by design.** Age-band policies, no cross-age social interaction, parental visibility, and validated content.
7. **Indian by default.** Local examples, Indian syllabi, Hindi and Marathi as first-class languages, and usable on a ₹8,000 Android phone on 3G/4G **[A]**.

## 6. The core learning loop (founder-confirmed)
**Discover → Understand → Visualise → Practise → Create → Evaluate → Recommend**

How each step works in the product **[R]**:

| Step | What the learner experiences | What the system does | MVP? |
|---|---|---|---|
| Discover | Pick a topic, type a question, or get a recommendation | Classifies the topic, checks age safety, maps to the skill graph | ✅ |
| Understand | Short, levelled explanation in their language, with local examples | Serves a validated lesson from the library, or generates one (validated, then cached) | ✅ |
| Visualise | Diagram, step animation or worked example | Structured diagram specs (e.g. Mermaid or SVG templates); no free image generation for kids | ✅ (diagrams only) |
| Practise | Quiz, matching, fill-in, flashcards | Activity Engine with validated answer keys | ✅ (3–4 types) |
| Create | Explain in your own words, draw, make a mini project | AI feedback against a rubric | ⚠️ "Explain it back" only in MVP |
| Evaluate | Mastery check, with feedback | Updates skill mastery from the evidence | ✅ |
| Recommend | "Next up" suggestions | Rules plus mastery gaps; ML later | ✅ (rule-based) |

## 7. What BALKADU is **not** (anti-goals) [R]
- Not a general-purpose chatbot or homework-answer machine.
- Not a short-video feed or social network (reels and creators are deferred to the Future module per D-002, and need their own review).
- Not an exam-coaching brand.
- Not "unlimited free AI".
- Not a data business: no ads aimed at children, no selling or training on child data.

## 8. North-star metric (proposed) [R] [Q-2]
**Weekly Mastered Skills per Active Learner (WMS).** This is the number of skills that move to "mastered" each week, per active learner, verified by evidence from activities.
- It measures learning, not screen time (brief principle).
- Supporting metrics: journey completion rate, D7/D30 retention, parent-report open rate, AI cost per active learner, paid conversion, school pilot renewal.

## 9. Long-term vision (3+ years; see [09-three-year-growth-strategy.md](../07-execution/ROADMAP.md))
BALKADU becomes the trusted learning layer for Indian families and schools: a curriculum-aware skill graph across languages, a proprietary engine that knows which activities create mastery, a school platform, and later a vetted creator ecosystem and global expansion. Global expansion is only worth doing once the India model shows learning gains and unit economics.
