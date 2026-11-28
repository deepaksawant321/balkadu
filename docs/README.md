# BALKADU · Documentation

Numbered by area. Each rule lives in **one** document; other documents link to it rather than restate it (review finding F28).

| Area | Document | Source of truth for |
|---|---|---|
| **00 Business strategy** | [BUSINESS_BLUEPRINT.md](00-business-strategy/BUSINESS_BLUEPRINT.md) | Strategy, segmentation, validation plan |
| | [MARKET_RESEARCH.md](00-business-strategy/MARKET_RESEARCH.md) | Market facts (with sources) |
| | [COMPETITIVE_ANALYSIS.md](00-business-strategy/COMPETITIVE_ANALYSIS.md) | Competitors and white space |
| | [SOURCES.md](00-business-strategy/SOURCES.md) | Every external fact and its reliability |
| **01 Product** | [PRODUCT_VISION.md](01-product/PRODUCT_VISION.md) | Vision, principles, north-star metric |
| | [PRODUCT_REQUIREMENTS.md](01-product/PRODUCT_REQUIREMENTS.md) | Requirements, business rules, NFRs (FR/BR/NFR/SEC/PRV IDs) |
| | [MODULE_CATALOGUE.md](01-product/MODULE_CATALOGUE.md) | Modules, scope tags, dependencies |
| | [USER_JOURNEYS.md](01-product/USER_JOURNEYS.md) | Journeys J1–J12 |
| **02 Design** | [DESIGN_SYSTEM.md](02-design/DESIGN_SYSTEM.md) + [design-tokens.json](02-design/design-tokens.json) | Brand, colour, type, age skins, accessibility |
| | [UX_SPECIFICATION.md](02-design/UX_SPECIFICATION.md) | Layouts, navigation, component requirements |
| | [SCREEN_CATALOGUE.md](02-design/SCREEN_CATALOGUE.md) + [mockups/](02-design/mockups/) | Screen-by-screen specs ([live canvas](https://claude.ai/artifact/48j7gMy9iECHVMKVPMJD82)) |
| **03 Architecture** | [SYSTEM_ARCHITECTURE.md](03-architecture/SYSTEM_ARCHITECTURE.md) | Technology choices, modules, deployment, ADRs |
| | [API_SPECIFICATION.md](03-architecture/API_SPECIFICATION.md) + [openapi.json](03-architecture/openapi.json) | API contract (**generated** from code) |
| | [SECURITY.md](03-architecture/SECURITY.md) | Threat model, controls, open security work |
| **04 Database** | [DATABASE_DESIGN.md](04-database/DATABASE_DESIGN.md) | Conventions and design decisions |
| | [ER_DIAGRAM.md](04-database/ER_DIAGRAM.md) | ER diagrams (column truth: [database/migrations](../database/migrations/)) |
| **05 AI engine** | [AI_ARCHITECTURE.md](05-ai-engine/AI_ARCHITECTURE.md) | Gateway, Gemini, generation, safety, evaluation, cost |
| | [PROMPTS.md](05-ai-engine/PROMPTS.md) | Prompt templates |
| | [LEARNING_INTELLIGENCE.md](05-ai-engine/LEARNING_INTELLIGENCE.md) | Scoring, mastery, recommendations, spaced repetition |
| **06 Business** | [REVENUE_MODEL.md](06-business/REVENUE_MODEL.md) | Revenue streams, AI cost model |
| | [FINANCIAL_PLAN.md](06-business/FINANCIAL_PLAN.md) | Running costs, runway, viability levers |
| | [GO_TO_MARKET.md](06-business/GO_TO_MARKET.md) | Launch geography, channels, timing, messaging |
| **07 Execution** | [ROADMAP.md](07-execution/ROADMAP.md) | MVP plan and 3-year strategy |
| | [IMPLEMENTATION_STATUS.md](07-execution/IMPLEMENTATION_STATUS.md) | What is built, tested and outstanding |
| | [DECISION_LOG.md](07-execution/DECISION_LOG.md) | Decisions D-001… |
| | [RISK_REGISTER.md](07-execution/RISK_REGISTER.md) · [OPEN_QUESTIONS.md](07-execution/OPEN_QUESTIONS.md) | Risks and open questions |
| | [CHANGELOG.md](07-execution/CHANGELOG.md) · [reviews/](07-execution/reviews/) | Documentation history and independent reviews |

`archive/` holds superseded material (business plan v1). The old `web/` reels-gate prototype at the repo root is reference only.
