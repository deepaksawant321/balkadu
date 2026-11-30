# BALKADU · Security & Privacy

**Version:** 0.1 · **Date:** 2026-11-29 · **Owner:** Founder
**Status:** This document is the single source of truth for security controls. Requirements originate in [PRD §9](../01-product/PRODUCT_REQUIREMENTS.md#9-security-and-privacy-requirements) (SEC-xx, PRV-xx); architecture context is in [SYSTEM_ARCHITECTURE.md §12](SYSTEM_ARCHITECTURE.md#12-security-architecture). Open issues come from the [2026-11-28 review](../07-execution/reviews/2026-11-28-independent-technical-review.md) (F-numbers).
**Legend:** ✅ implemented and tested · 🟡 partial · ❌ not yet · **[L]** needs legal confirmation

---

## 1. What we protect

| Asset | Classification | Why it matters |
|---|---|---|
| Child learner profiles (nickname, birth month/year, school/class, interests) | **Restricted: children's personal data** | DPDP: verifiable parental consent, no tracking or targeted ads, erasure rights |
| Parental consent records | **Restricted: legal evidence** | Must be provable and survive erasure for the retention period **[L]** |
| Learner free text (follow-up questions, explain-back answers) | **Restricted** | May contain anything a child types; short retention (90 days for minors) |
| Learning history (attempts, evidence, mastery, XP) | Confidential | Shown to parents/teachers; never used for ads or model training |
| Adult accounts (phone, birth year) | Confidential | Login identifiers |
| Sessions, PINs, passwords | **Secret** | Account takeover |
| Content library and answer keys | Internal (integrity-critical) | Wrong content harms learning and trust |
| AI provider credentials and budgets | Secret | Cost abuse |

## 2. Threat model (STRIDE summary)

| Threat | Example | Primary controls | Status |
|---|---|---|---|
| **Spoofing** | Brute-forcing a child's PIN login | Per-username lockout ✅; per-IP/global limits, device enrolment ❌ (F3, **P0**) | 🟡 |
| Spoofing | OTP abuse / SMS pumping | Per-phone limits ✅; trustworthy client IP ❌ (F2, **P0**); daily SMS budget ❌ | 🟡 |
| Spoofing | Login CSRF | Origin check when present ✅; require `Sec-Fetch-Site`/Origin always ❌ (F10) | 🟡 |
| **Tampering** | Editing consent evidence | Append-only trigger + no DELETE grant ✅ (tested on real Postgres only, F14) | 🟡 |
| Tampering | Wrong answer keys reaching children | Verified-key-only scoring (DB CHECK) ✅ (schema); reviewed-only content for under-13s ❌ (F5, **P0**) | 🟡 |
| **Repudiation** | "I never withdrew consent" | Audit log (append-only, pseudonymous) ✅ | ✅ |
| **Information disclosure** | One parent reading another child's profile | Object-level checks returning 404 ✅ (tested) | ✅ |
| Information disclosure | Personal data in logs | Redacting log processor ✅; no input echo in errors ✅ | ✅ |
| Information disclosure | Child data in shared caches | `Cache-Control: no-store` on API ✅ | ✅ |
| **Denial of service** | CPU exhaustion via password hashing | Argon2 off the event loop ❌ (F8); rate limits before hashing ❌ | ❌ |
| DoS | AI cost exhaustion | Per-profile quotas + global budget (designed) ❌ (AI gateway not built) | ❌ |
| **Elevation of privilege** | A child leaving child mode | PIN required to exit, with lockout ✅ (tested) | ✅ |
| Elevation | Staff API misuse | Admin API off by default ✅; staff MFA/IAP ❌ | 🟡 |

## 3. Controls in place (increment 1)

| Area | Control | Code |
|---|---|---|
| Sessions | 256-bit opaque tokens; only SHA-256 stored; `__Host-` cookies (Secure, HttpOnly, SameSite=Lax); server-side revocation; rolling expiry | `backend/balkadu/modules/identity/service.py` |
| CSRF | Double-submit token for cookie-authenticated unsafe requests; every unsafe request must prove same origin (`Origin` allow-list, else `Sec-Fetch-Site: same-origin`, else allowed `Referer`), including logins | `backend/balkadu/platform/http.py` |
| OTP | 6 digits, 5-min TTL, HMAC-hashed, single use, cooldown, hourly limits, lockout after 5 failures | `identity/service.py` (`OtpService`) |
| Secrets at rest | Argon2id (m=19 MiB, t=2) for PINs and passwords | `backend/balkadu/platform/security.py` |
| Age gate | Under-18s get no account and nothing is stored | `identity/service.py` (`login_or_signup`) |
| Consent | Purpose-scoped records; HMAC pseudonymous refs; append-only; production refuses an unapproved verification method | `family/service.py`, `family/consent.py`, `database/migrations/0002` |
| Authorisation | Default-deny object checks; child-mode restrictions; learner sessions limited to their own profile | `family/service.py` (`load_accessible`), `identity/deps.py` |
| Erasure | Single-cascade erasure functions keeping consent evidence | `database/migrations/0009` |
| Logging | PII-redacting structlog; request IDs | `backend/balkadu/platform/logging.py` |
| Headers | nosniff, frame deny, COOP, referrer policy, `no-store` | `platform/http.py` |
| Config guards | Production refuses: no Redis, console SMS, unapproved consent method, any default key, unset proxy hops | `platform/config.py` |
| Key separation | Separate keys for OTP (`OTP_PEPPER`), IP/UA hashing (`HASH_KEY`) and pseudonymous references (`REF_KEYS`, versioned; each reference stores its key version); all ≥ 32 chars and distinct | `platform/config.py`, migration 0014 |
| Account deletion | Grace period suspends the account; signing in needs an explicit cancel | `identity/service.py`, `family/service.py` |
| Failure counters | Lockout counters written in their own transaction after the failed request, never by a mid-request commit | `platform/db.py` (`write_after_request`) |
| Client IP | Read from the right of `X-Forwarded-For`, trusting only `BALKADU_TRUSTED_PROXY_HOPS` entries (2 behind the Google load balancer); forged entries ignored | `platform/http.py` |
| SMS cost cap | Global daily OTP SMS budget (`BALKADU_OTP_MAX_SMS_PER_DAY`), then 503 `otp_unavailable` | `identity/service.py` |
| Unit of work | Commit runs before the response is sent; a failed commit returns 500 | `platform/deps.py` |
| Child PIN login | PINs work only on devices a guardian enrolled (`identity.enrolled_devices`); per-IP failure throttle before hashing; global breaker on the password path; lockouts audited; random username suffixes; Argon2 in a bounded thread pool | `identity/service.py`, migration 0011 |
| Child content safety | Under-13s: reviewed library only, no AI free text (D-012); database CHECKs and trigger; 5% human-review sample of auto content | migration 0012, `family/policy.py` |
| AI gateway | Learner text only in `<learner_input>` in the user turn, escaped; under-13s refused for free-text tasks (D-012); production requires Vertex AI (service account, no API keys); every call costed and logged without prompts or outputs; budgets fail closed at the limit and for unpriced models | `modules/ai_gateway/` |
| Safety protocol | Self-harm signals get fixed reviewed text with helplines (never model text) and a P1 case written outside the request transaction; no topic content shown; learner words not stored | `studio/service.py` |
| Generated content | 13+ only (API and database); band, script and schema checks; answer keys independently verified before they count; output moderation for minors; failures refund the allowance; per-learner daily allowance and one open job | `studio/generation.py` |
| Learner content | Answer keys never sent to learners; under-13s see only human-reviewed journeys (API and database); journeys pinned per session | `content/library.py` |
| Erasure job | `python -m balkadu.platform.maintenance` runs due deletions and retention; non-zero exit on failures | `platform/maintenance.py` |

## 4. Open security work (tracked)

| ID | Item | Priority |
|---|---|---|
| F2 (infra) | Cloud Armor rate rules; confirm the load balancer's `X-Forwarded-For` format on a real request (code fixed) | P0 (deploy) |
| F3 (rest) | Send the parent an alert on `learner.login_locked` (needs notifications); device-enrolment UI (code fixed) | P1 |
| F4 (infra) | Cloud Scheduler → Cloud Run Job for the maintenance job; alert on non-zero exit or no `nightly_maintenance` log in 26 h (code fixed) | P0 (deploy) |
| F8 | Argon2 in a thread pool is done for identity hashing; check other modules as they add hashing | P2 |
| — | Staff TOTP + Identity-Aware Proxy before enabling the admin API | P1 (before staff use) |
| — | Real SMS (DLT) and email providers with processor agreements **[L]** | Before pilot |
| — | DPIA-style review, retention periods and breach playbook **[L]** | Before pilot |
| — | Penetration test / structured security review (SEC-14) | Before pilot |

## 5. Data handling rules (apply to all new code)
1. No personal data in logs, analytics events, AI-call records or URLs.
2. Every endpoint touching a minor's data calls the consent gate (`family.service.require_eligible` or equivalent).
3. Objects are authorised at the service layer; "not yours" returns 404.
4. Children's data is never used for advertising or to train AI models.
5. New tables holding personal data must cascade from `family.learner_profiles` or `identity.accounts`, or be listed in `platform.erase_*`.
6. Secrets only from Secret Manager / environment; never in code, images or CI logs.

## 6. Incident response (summary)
Detect (alerts, user reports) → contain (revoke sessions, disable features via flags, rotate keys) → assess (scope of personal data) → notify the Data Protection Board and affected parents within DPDP timelines **[L]** → fix and write a post-mortem in `docs/07-execution/reviews/`. A full runbook is a pre-pilot task.
