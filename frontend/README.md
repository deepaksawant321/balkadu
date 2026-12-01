# BALKADU frontend

Next.js (App Router) + TypeScript web app, per [SYSTEM_ARCHITECTURE.md §5](../docs/03-architecture/SYSTEM_ARCHITECTURE.md#5-frontend-architecture). **Status:** F1 scaffold ([DEVELOPMENT_PLAN.md](../docs/07-execution/DEVELOPMENT_PLAN.md)); the real screens start with F2.

The old `web/` prototype is reference only (ADR-007).

## Stack (exact versions in `package.json`)
- Next.js 16 (Turbopack; middleware is called **proxy** in this version: `src/proxy.ts`), React 19, TypeScript strict.
- Tailwind CSS v4. The theme is **generated** from [`docs/02-design/design-tokens.json`](../docs/02-design/design-tokens.json).
- next-intl: EN / HI / MR. English has no URL prefix; `/hi/…` and `/mr/…` for the others.
- openapi-fetch with types **generated** from [`docs/03-architecture/openapi.json`](../docs/03-architecture/openapi.json).
- Vitest + Testing Library (jsdom).

## Commands
```
npm install
npm run dev          # http://localhost:3000; /api/* is forwarded to the backend
npm run tokens       # regenerate src/styles/tokens.css and theme.css after editing design-tokens.json
npm run api          # regenerate src/lib/api/schema.d.ts after the backend contract changes
npm run lint && npm run typecheck && npm test
npm run build && npm run budget   # initial JS per page ≤ 250 KB gzipped (NFR-01)
```
CI (`.github/workflows/ci.yml`, job `frontend`) fails if the generated tokens or API types are stale, and runs lint, types, tests, build and the budget.

## Layout
```
messages/{en,hi,mr}.json   UI strings (same keys in every file; a test checks it)
scripts/                   build-tokens.mjs, check-bundle.mjs
src/app/[locale]/          pages and the root layout (fonts, data-skin, i18n provider)
src/i18n/                  routing, request config, locale-aware Link/redirect
src/lib/api/               generated schema + typed client (CSRF header, problem details)
src/lib/skins.ts           band → skin (sprout, explorer, focus, studio)
src/styles/                generated token CSS; don't edit by hand
src/proxy.ts               locale detection and prefixes only
```

## Conventions
- **Tokens only:** colours, type, radius and shadows come from the generated theme (`bg-surface`, `text-ink`, `text-h1`, `rounded-card`, `shadow-2` …). `rounded-card` and the type scale follow the skin set as `data-skin` on `<html>`.
- **Skins:** guests and parents get Studio; profiles get their band's skin. Dark mode exists only for Studio and Focus (OS setting, or `data-theme` on `<html>`).
- **Devanagari** gets 1.15× line height automatically through `lang` on `<html>`.
- **API calls** go to the same origin (`/api/...`) so the session cookie, the CSRF double-submit and the backend's origin check work. Errors are problem details; show messages by their `code`.
- **Scores, XP and mastery always come from the server**; never compute them in the browser.

## Clickable demo (screens F2–F6 on demo data)
Every screen in [SCREEN_CATALOGUE.md](../docs/02-design/SCREEN_CATALOGUE.md) up to S-PAR-04 is built and runs **without the backend**, on demo data in `src/lib/demo/` (state kept in `localStorage`; Settings → "Reset demo data"). The end-to-end paths:

| Journey | Start at | Path |
|---|---|---|
| J1 adult signup | `/start` | language → birth year (≤ 2008) → phone → OTP (any 6 digits; `000000` shows the error) → terms → onboarding → first-run home |
| J1 Alt B under-18 | `/start` | birth year after 2008 → "Ask a parent" |
| Learning loop | `/app` → a journey | Discover → Understand (key terms) → Visualise → Practise (MCQ, matching, fill-in) → Create (explain-back 13+, flashcards 9–12) → Evaluate (+ badge) → Recommend |
| Generation fallback | `/app/learn`, search an unknown topic | pulsing ring → fallback with ready lessons |
| Profiles + child mode | `/signin` → `/profiles` | Meera → Sprout mode (`/kids/meera`, narrated, 3-min demo time budget); parent lock = hold 2 s, PIN `1234` |
| J2 / J6 parent | `/parent` | child detail tabs, controls (band caps, 2-step withdraw), weekly reports, `/parent/add-child` consent flow |

Switch profiles (Priya 18+, Aarav 9–12, Riya 13–17, Meera 5–8) to see the four skins. App-internal copy is English for now; the landing page and navigation are translated (EN/HI/MR). Wiring the screens to the API replaces `useDemo()` calls.

## Local development with the backend
- Run the API on `http://127.0.0.1:8000` (or set `BALKADU_API_ORIGIN`).
- The backend only accepts unsafe requests from allowed origins: add the dev origin, e.g. `BALKADU_ALLOWED_ORIGINS='["http://localhost:3000"]'`, in `backend/.env`.

## Translations
Hindi and Marathi strings are first drafts and need review by a native speaker before the pilot (PRD P6).
