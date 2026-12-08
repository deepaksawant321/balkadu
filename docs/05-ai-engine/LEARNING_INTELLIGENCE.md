# BALKADU · Learning Intelligence

Deterministic learning algorithms: scoring, evidence, knowledge graph, mastery, recommendations and spaced repetition. LLM boundary and gateway: [AI_ARCHITECTURE.md](AI_ARCHITECTURE.md). Prompts: [PROMPTS.md](PROMPTS.md).

**Legend:** 🤖 LLM-generated · ⚙️ deterministic · **[A]** assumption

## Contents
- [6. Assessment and answer evaluation](#6-assessment-and-answer-evaluation)
- [7. Knowledge graph](#7-knowledge-graph)
- [8. Skill mastery calculation (⚙️ fully deterministic)](#8-skill-mastery-calculation--fully-deterministic)
- [9. Learning recommendations (⚙️ fully deterministic in MVP)](#9-learning-recommendations--fully-deterministic-in-mvp)
- [10. Spaced repetition and retention measurement (⚙️)](#10-spaced-repetition-and-retention-measurement-)

## 6. Assessment and answer evaluation

### 6.1 Deterministic scoring (⚙️) for MCQ, matching and fill-in
| Type | Rule |
|---|---|
| MCQ | `selected_index == served_correct_index` (after un-shuffling) |
| Matching | Correct only if all pairs match; partial pairs are shown in the UI but the attempt is scored all-or-nothing **[A]** |
| Fill-in | `normalise(response) ∈ normalise(accepted)`, or numeric equivalence within `tolerance`, or SymPy equivalence for `fraction`/`expression` kinds |
| Flashcard | Self-rated; never scored; never evidence |

**Normaliser** (`activities.normalise`, pure function, exhaustively unit-tested):
1. Unicode NFC; trim; collapse internal whitespace; case-fold (Latin).
2. Devanagari digits → ASCII (`०१२३४५६७८९` → `0123456789`).
3. Strip a trailing unit if it equals the item's `unit` (e.g. "6 cm" → "6" when unit = "cm").
4. Numbers: remove Indian/Western thousands separators; accept `.` decimals; `½ ⅓ ¼ ¾` → `1/2` etc.
5. Fractions/expressions: parse with SymPy in the sandbox and compare with `simplify(a − b) == 0`. Equivalent forms (2/4 vs 1/2) count as correct **only if** the item allows equivalents (`accepted` contains the marker `"=equiv"`).
6. Text: optional transliteration-insensitive match for single-word science terms in hi/mr (accepted list holds both scripts).

### 6.2 Evidence builder (⚙️)
Creates `intelligence.evidence` only when the attempt is mastery-eligible (`counts_for_mastery = true`: verified key, item linked to a skill, not a rapid guess). Outcome value `y`:

| Situation | y |
|---|---|
| Correct, first attempt, no hint | 1.0 |
| Correct, first attempt, 1 hint | 0.8 |
| Correct, first attempt, 2 hints | 0.6 |
| Correct, second attempt | 0.5 − 0.1 × hints (min 0.3) |
| Wrong after both attempts | 0.0 |
| Explain-it-back (counted) | rubric_score / 3 |

Weight `w`: 1.0 by default; 0.2 when answered in < 1 s (rapid guess); explain-back `w = grading confidence`; diagnostics 1.0.

### 6.3 Explain-it-back grading (🤖 with ⚙️ gate)

```python
class RubricJudgement(BaseModel):
    key_ideas_present: list[bool]                 # aligned with rubric_key_ideas
    misconception_detected: str | None = Field(default=None, max_length=160)
    score: int = Field(ge=0, le=3)                # 0 none, 1 partial, 2 good, 3 complete & accurate
    strengths: str = Field(max_length=240)
    one_improvement: str = Field(max_length=240)
    off_topic_or_unsafe: bool
    confidence: float = Field(ge=0, le=1)
```
Prompt essentials (`explain/grade.v1.j2`): grade **only** against the listed key ideas and the exemplar; reward correct ideas in any wording or language mix; do not penalise spelling or grammar; never reveal the exemplar verbatim; feedback ≤ 80 words, encouraging, for the band; set `off_topic_or_unsafe` instead of grading problematic text.

⚙️ Gate:
- `score` is recomputed as a cross-check: 3 if all key ideas are present and no misconception; 2 if ≥ ⅔ present; 1 if any; else 0. If it differs from the model's score by more than 1 → lower confidence by 0.3.
- `counted = confidence ≥ 0.7 and not off_topic_or_unsafe` **[A: calibrate against human grades, §12]**.
- Uncounted attempts show the feedback labelled "Practice feedback" and create no evidence (FR-M3-05).

### 6.4 Item health monitoring (⚙️, proprietary signal)
Per verified item, the system tracks first-attempt correctness by band and the report rate. Flags: correctness < 15% or > 97% after ≥ 50 attempts (miscalibrated difficulty or a broken key), report rate > 2%, or a large gap between strong and weak learners (discrimination near zero or negative). Flagged items go to `content.review_tasks` (reason `reverification`).

---

## 7. Knowledge graph

### 7.1 Structure (from the database design)
Nodes: `subject → chapter → skill` (curriculum tree) plus `topic` nodes for open journeys. Edges: `part_of`, `prerequisite` (DAG), `related`. Board tags map skills to CBSE and Maharashtra SSC chapters and classes.

### 7.2 Building the pilot graph (🤖 proposes, 👩‍🏫 approves, ⚙️ enforces)
1. Reviewers import chapter lists for Classes 4–9 Maths and Science (both boards).
2. 🤖 `graph.propose_skills` drafts 4–12 skills per chapter, each with a code, title (EN/HI/MR), class range and prerequisite candidates.
3. Reviewers accept, edit or reject proposals in the admin console. ⚙️ inserts nodes and edges; the cycle trigger rejects invalid prerequisite chains.
4. 🤖 drafts board mappings; reviewers confirm.

```python
class SkillProposal(BaseModel):
    code: str = Field(pattern=r"^[A-Z0-9_.]{3,80}$")
    title_en: str = Field(max_length=80)
    title_hi: str = Field(max_length=80)
    title_mr: str = Field(max_length=80)
    description_en: str = Field(max_length=240)
    class_min: int = Field(ge=1, le=12)
    class_max: int = Field(ge=1, le=12)
    prerequisite_codes: list[str] = Field(max_length=4)
    evidence_of_mastery: str = Field(max_length=200)   # "can order 3 unit fractions"

class ChapterSkillMap(BaseModel):
    chapter_ref: str
    skills: list[SkillProposal] = Field(min_length=1, max_length=12)
```

### 7.3 Mapping open journeys to skills (⚙️ + 🤖)
For a generated journey: ⚙️ nearest skills by embedding (top 5 with cosine ≥ 0.75) → 🤖 `graph.map_topic` chooses 0–2 skills with confidence → ⚙️ accepts only if confidence ≥ 0.8 **and** the skill's class range fits the learner's band. Otherwise the journey attaches to a `topic` node (explored, no mastery, FR-M4-02).

**Built so far:** the shortlist is the active skills in the topic's subject that fit the class range (up to 60), not an embedding search. The best match tags every question of the lesson (one skill, not two), and the journey itself stays under its topic node.

### 7.4 Graph services (⚙️)
- `next_skills(profile, subject)`: unmastered skills whose prerequisites are mastered or fading (SQL in the database design §6.4).
- `prerequisite_gap(profile, skill)`: the nearest unmastered prerequisites (BFS, depth ≤ 3). Used when a learner struggles (mastery < 40 after 3 sessions).
- `chapter_progress(profile, chapter)`: counts per mastery state for the dashboard and teacher views.

---

## 8. Skill mastery calculation (⚙️ fully deterministic)

**Model `elo-v1`**: a one-parameter logistic (Rasch/Elo-style) estimate of learner ability per skill, with item difficulty. It's transparent, cheap and easy to explain to parents ("based on how many questions of this difficulty you get right"), and its parameters can be calibrated from aggregate data later.

### 8.1 Definitions
- Learner ability on a skill: θ (logit), stored in `mastery.params.theta`. Initial θ₀ = −0.5.
- Item difficulty: b. Initial from the authored difficulty d ∈ {1..5}: **b = 0.8 × (d − 3)** → {−1.6, −0.8, 0, 0.8, 1.6}. Replaced by calibrated b once available (§8.6).
- Expected success: **p = σ(θ − b)**, where σ(x) = 1 / (1 + e^(−x)).
- Learning rate: **K = max(0.15, 0.8 / (1 + n/10))**, n = number of prior evidence rows for this learner-skill.
- Update per evidence row: **θ ← θ + K · w · (y − p)** (y and w from §6.2).
- Displayed mastery: **score = 100 · σ(θ)** (ability against a difficulty-3 reference item), rounded to 2 decimals.

### 8.2 State machine
```mermaid
stateDiagram-v2
  [*] --> not_started
  not_started --> learning: first evidence, score < 50
  not_started --> practising: first evidence, score ≥ 50
  learning --> practising: score ≥ 50
  practising --> learning: score < 50
  practising --> mastered: score ≥ 80 AND distinct_days ≥ 2
  mastered --> practising: score < 80 after new evidence
  mastered --> fading: memory model R < 0.80 OR 21 days without evidence
  fading --> mastered: review session with q ≥ 0.6 and score ≥ 80
  fading --> practising: review session with q < 0.6
```
These rules match the CHECK constraints on `intelligence.mastery` (database design §6.3). `mastered_at` is set on the first transition into `mastered` and kept.

### 8.3 Worked example (also a unit-test vector)
Skill difficulty-3 items (b = 0), θ₀ = −0.5:

| Step | Outcome | n | K | p | θ after | score |
|---|---|---|---|---|---|---|
| 1 | correct first try (y = 1) | 0 | 0.800 | 0.3775 | −0.0020 | 49.95 → `learning` |
| 2 | correct first try (y = 1) | 1 | 0.7273 | 0.4995 | 0.3620 | 58.95 → `practising` |
| 3 | wrong (y = 0) | 2 | 0.6667 | 0.5895 | −0.0310 | 49.22 → `learning` |

(Tolerance in tests: ±0.05 on θ, ±0.1 on score.)

### 8.4 Recompute and invalidation
- **Incremental:** on each `AttemptRecorded` event (same transaction as evidence insert).
- **Full recompute:** replay all non-invalidated evidence in `occurred_at` order when (a) an item is invalidated (BR-CNT-6), (b) `model_version` changes, (c) calibrated difficulties are published. A job runs per affected learner-skill; it is idempotent.
- `distinct_days` = count of distinct `evidence_date` values among non-invalidated evidence with y ≥ 0.5.

### 8.5 Mastery → difficulty for personalisation (⚙️)
| Score | Target difficulty |
|---|---|
| < 30 | 1 |
| 30–49 | 2 |
| 50–69 | 3 |
| 70–84 | 4 |
| ≥ 85 | 5 |

### 8.6 Difficulty calibration (proprietary, P2)
After ≥ 200 first attempts on an item, a nightly job fits b per item by maximum likelihood with learner abilities held fixed (a Rasch fit using **de-identified** aggregates), with shrinkage toward the authored difficulty: `b_cal = (N·b_mle + 100·b_auth) / (N + 100)`. Calibrated values are versioned (`calibration_version`). A new version triggers a recompute (§8.4). This is a core piece of proprietary intelligence: difficulty measured on Indian learners, in their languages.

---

## 9. Learning recommendations (⚙️ fully deterministic in MVP)

### 9.1 Candidate generation
| Type | Source | Eligibility |
|---|---|---|
| `continue` | `studio.journey_sessions` in progress | Last activity ≤ 14 days |
| `assignment` (P2) | School assignment not completed | Due within 7 days |
| `review` | Memory model: R(now) < 0.90 for mastered/fading skills | Not reviewed today |
| `practise` | Skills in `learning`/`practising` with evidence in the last 30 days | Not practised today |
| `next` | `next_skills()` from the graph | In the learner's class range ±1 |
| `curiosity` | Topics related to interests or recent explorations (`related` edges, popular safe journeys) | Band-appropriate, library-reviewed for under-13s |

### 9.2 Scoring and ranking
```text
priority =
  continue:    100
  assignment:   95
  review:       70 + 30·(0.90 − R)/0.90          # more urgent as recall drops
  practise:     60 + (80 − score)/4              # closer to mastery → slightly lower; struggling → higher
  next:         55 + 5·(share of prerequisites mastered)
  curiosity:    40 + 10·interest_match
penalties: −30 if the same skill was dismissed in the last 3 days; −15 for a 3rd item from the same subject in the top 5
```
Selection: the top 5 after constraints, with at most 1 `continue`, at most 2 `review`, and at least 1 `curiosity` when available (keeps curiosity alive, a product principle).

### 9.3 Constraints (hard, ⚙️)
Parent-blocked categories, band policy (under-13s, 5–8 and 9–12: catalogue `library_reviewed` only, D-012), content status `published`, language availability (falls back to EN with a label), time limit reached → no new journeys.

### 9.4 Explanations ("Because…", FR-M4-08)
Every recommendation carries a `reason_code` + parameters, rendered from i18n templates (no LLM), e.g. `review_due {skill, days_since}` → "Because you mastered *States of matter* 23 days ago".

### 9.5 Learning-to-rank (P2, proprietary)
Log impressions and outcomes (started, completed, mastery delta within 7 days) as de-identified aggregates. Evaluate offline, then online with a constrained bandit over the **weights** in §9.2 (never over safety constraints, and no experiments on rewards or time for under-13s).

---

## 10. Spaced repetition and retention measurement (⚙️)

### 10.1 Memory model `mem-v1` (FSRS-inspired)
Per learner-skill (stored in `mastery.params.memory`):
- **Stability S** (days): the interval at which recall probability falls to 90%.
- **Retrievability** after t days since the last successful review: **R(t) = (1 + (19/81) · t / S)^(−0.5)**. This power curve, used by the open FSRS algorithm, gives R = 0.90 exactly at t = S.
- **Initial stability** when the skill first reaches `practising` or `mastered`: S₀ = 1 + 3·a days, where a = first-attempt accuracy that day (1 to 4 days).
- **Review session** (a day's evidence on the skill, quality q = mean y of first-attempt items that day):
  - Success (q ≥ 0.6): **S ← S · max(1.2, 1 + 2·(1 − R)·(0.5 + q))**. Recalling at lower R strengthens memory more (desirable difficulty).
  - Lapse (q < 0.6): **S ← max(0.5, 0.35 · S)**.
- **Next review due** when R reaches 0.90, i.e. after **t = S** days. **Fading** when R < 0.80 (t ≈ 2.4·S) or 21 days without evidence (PRD backstop).

### 10.2 Worked example (unit-test vector)
Mastered with a = 1.0 → S₀ = 4. Review on day 4 (R = 0.90) with q = 1.0 → S = 4 × max(1.2, 1 + 2·0.10·1.5) = 4 × 1.30 = **5.2** days. Review on day 10 instead (t = 10, R = (1 + 0.2346·10/4)^(−0.5) = 0.794) with q = 1.0 → S = 4 × (1 + 2·0.206·1.5) = **6.47** days.

### 10.3 Review sessions
`review` journeys are short (3 items, about 2 minutes): verified items for the skill **not seen in the last 7 days**, at the current target difficulty, with flashcards as warm-ups for 13+ (no evidence). The quick review offered to returning learners (J12) bundles up to 3 due skills.

### 10.4 Retention measurement (product and research metrics)
| Metric | Definition | Use |
|---|---|---|
| Delayed recall accuracy | First-attempt accuracy on review items, bucketed by days since last success (1–3, 4–10, 11–30, 30+) | Is learning sticking? |
| 7-day / 21-day retention rate | Share of skills mastered ≥ 7 / ≥ 21 days earlier that are recalled with q ≥ 0.6 at the next review | North-star companion metric |
| Model calibration | Brier score and calibration curve of predicted R vs observed success; target Brier < 0.20 **[A]** | Tune `mem-v1` constants on aggregate data (proprietary) |
| Mastery durability | Share of `mastered` skills that become `fading` within 30 days | Content and sequence quality |
| Learning gain (G1) | Pre/post diagnostic difference (FR-M4-09) | Pilot success criterion |

Constants (1.2, 2, 0.35, the 0.6 threshold, S₀) are **v1 defaults** to re-fit on pilot data. Fitting uses de-identified review logs only.

---

