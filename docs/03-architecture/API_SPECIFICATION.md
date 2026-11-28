# BALKADU · API Specification

**Generated** from the FastAPI application by `backend/scripts/export_openapi.py`. Do not edit by hand;
change the code and regenerate. The machine-readable contract is [openapi.json](openapi.json).

## Conventions
- Base path `/api/v1`. JSON bodies use **camelCase**. Unknown fields are rejected (422).
- Errors are `application/problem+json`: `{type, title, status, code, detail, requestId, …}`. Clients key
  messages on `code`; `detail` is English fallback text. Validation errors never echo submitted values.
- **Auth:** session cookie `__Host-bk_session` (HttpOnly, Secure, SameSite=Lax). Every POST/PUT/PATCH/DELETE
  made with a session cookie must send `X-CSRF-Token` equal to the `__Host-bk_csrf` cookie, and a same-origin
  `Origin` when present.
- **Access levels** used below: *public* · *any session* (adult, parent, learner PIN/teen) · *account*
  (adult/parent, not in child mode) · *staff* (staff role; admin API disabled unless `BALKADU_ADMIN_API_ENABLED`).
- Rate-limit and lockout responses are 429 with `Retry-After`.


## Endpoints

### admin:content

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| POST | `/api/v1/admin/content/edges` | `EdgeCreate` | 204 — | staff |
| POST | `/api/v1/admin/content/edges/delete` | `EdgeCreate` | 204 — | staff |
| POST | `/api/v1/admin/content/nodes` | `NodeCreate` | 201 `NodeDetail` | staff |
| PATCH | `/api/v1/admin/content/nodes/{node_id}` | `NodeUpdate` | 200 `NodeDetail` | staff |
| PUT | `/api/v1/admin/content/nodes/{node_id}/board-tags` | `BoardTag[]` | 204 — | staff |

### content

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| GET | `/api/v1/content/boards` | — | 200 `BoardOut[]` | public |
| GET | `/api/v1/content/nodes` | — | 200 `NodeOut[]` | public |
| GET | `/api/v1/content/nodes/{node_id}` | — | 200 `NodeDetail` | public |
| GET | `/api/v1/content/subjects` | — | 200 `SubjectOut[]` | public |
| GET | `/api/v1/content/topics/search` | — | 200 `TopicHit[]` | public |

### family

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| DELETE | `/api/v1/account` | — | 202 `DeletionScheduled` | account |
| GET | `/api/v1/consent/notice` | — | 200 `ConsentNoticeOut` | public |
| GET | `/api/v1/profiles` | — | 200 `ProfileOut[]` | any session |
| POST | `/api/v1/profiles/children` | `ChildProfileCreate` | 201 `ProfileOut` | account |
| POST | `/api/v1/profiles/self` | `SelfProfileCreate` | 201 `ProfileOut` | account |
| DELETE | `/api/v1/profiles/{profile_id}` | — | 202 `DeletionScheduled` | account |
| GET | `/api/v1/profiles/{profile_id}` | — | 200 `ProfileOut` | any session |
| PATCH | `/api/v1/profiles/{profile_id}` | `ProfileUpdate` | 200 `ProfileOut` | account |
| POST | `/api/v1/profiles/{profile_id}/consent/withdraw` | — | 202 `DeletionScheduled` | account |
| GET | `/api/v1/profiles/{profile_id}/controls` | — | 200 `ControlsView` | account |
| PATCH | `/api/v1/profiles/{profile_id}/controls` | `ControlsUpdate` | 200 `ControlsView` | account |
| PUT | `/api/v1/profiles/{profile_id}/credential` | `LearnerCredentialSet` | 200 `LearnerCredentialOut` | account |
| POST | `/api/v1/profiles/{profile_id}/deletion/cancel` | — | 200 `ProfileOut` | account |
| POST | `/api/v1/session/active-profile` | `ActiveProfileSet` | 204 — | any session |

### identity

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| PUT | `/api/v1/account/pin` | `PinSet` | 204 — | account |
| POST | `/api/v1/auth/learner/login` | `LearnerLogin` | 200 `LearnerLoginResult` | public |
| POST | `/api/v1/auth/learner/password` | `PasswordChange` | 204 — | any session |
| POST | `/api/v1/auth/logout` | — | 204 — | any session |
| POST | `/api/v1/auth/logout-all` | — | 204 — | account |
| GET | `/api/v1/auth/me` | — | 200 `MeOut` | any session |
| POST | `/api/v1/auth/otp/request` | `OtpRequest` | 202 `OtpRequestResult` | public |
| POST | `/api/v1/auth/otp/verify` | `OtpVerify` | 200 `LoginResult` | public |
| GET | `/api/v1/devices` | — | 200 `DeviceOut[]` | account |
| POST | `/api/v1/devices` | — | 201 `DeviceOut` | account |
| DELETE | `/api/v1/devices/{device_id}` | — | 204 — | account |
| POST | `/api/v1/session/exit-child-mode` | `PinVerify` | 204 — | any session |

### platform

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| GET | `/api/health` | — | 200 JSON | public |

## Schemas

- **AccountOut**: `id`, `locale`, `phoneMasked`, `isStaff`
- **ActiveProfileSet**: `profileId`, `childMode`?
- **BoardOut**: `code`, `name`
- **BoardTag**: `boardCode`, `classLevel`, `chapterRef`?
- **ChildProfileCreate**: `displayName`, `birthYear`, `birthMonth`, `preferredLanguage`?, `accessMode`?, `schoolName`?, `classLevel`?, `board`?, `avatarKey`?, `interests`?, `consent`
- **ConsentGrant**: `noticeId`, `purposes`, `declaration`
- **ConsentNoticeOut**: `id`, `version`, `language`, `purposes`
- **ControlCaps**: `band`, `timeLimit`, `maxFollowupsPerDay`, `generationsAllowed`, `maxGenerationsPerDay`, `conversationReviewAvailable`, `blockableCategories`
- **ControlsOut**: `dailyTimeLimitMin`, `aiFollowupsPerDay`, `generationsEnabled`, `generationsPerDay`, `blockedCategories`, `conversationReview`, `weeklyEmail`
- **ControlsUpdate**: `dailyTimeLimitMin`?, `aiFollowupsPerDay`?, `generationsEnabled`?, `generationsPerDay`?, `blockedCategories`?, `conversationReview`?, `weeklyEmail`?
- **ControlsView**: `controls`, `caps`, `updatedAt`
- **DeletionScheduled**: `subjectId`, `graceUntil`
- **DeviceOut**: `id`, `createdAt`, `lastUsedAt`, `thisDevice`
- **EdgeCreate**: `fromNode`, `toNode`, `relation`, `weight`?
- **I18nText**: `en`, `hi`?, `mr`?
- **LearnerCredentialOut**: `username`, `kind`
- **LearnerCredentialSet**: `secret`, `username`?
- **LearnerLogin**: `username`, `secret`
- **LearnerLoginResult**: `profileId`, `mustChangePassword`
- **LoginResult**: `account`, `isNew`
- **MeOut**: `kind`, `account`, `learnerProfileId`, `activeProfileId`, `childMode`
- **NodeCreate**: `kind`, `code`?, `subjectCode`?, `title`, `description`?, `classMin`?, `classMax`?, `parentId`?, `status`?
- **NodeDetail**: `id`, `kind`, `code`, `subjectCode`, `title`, `description`, `classMin`, `classMax`, `status`, `parent`, `children`, `prerequisites`, `boardTags`
- **NodeOut**: `id`, `kind`, `code`, `subjectCode`, `title`, `description`, `classMin`, `classMax`, `status`
- **NodeUpdate**: `title`?, `description`?, `classMin`?, `classMax`?, `status`?
- **OtpRequest**: `phone`
- **OtpRequestResult**: `status`?, `resendAfterSeconds`
- **OtpVerify**: `phone`, `code`, `signup`?, `cancelDeletion`?
- **PasswordChange**: `current`, `new`
- **PinSet**: `pin`
- **PinVerify**: `pin`
- **ProfileOut**: `id`, `kind`, `displayName`, `band`, `preferredLanguage`, `avatarKey`, `accessMode`, `status`, `schoolName`, `classLevel`, `board`, `interests`, `username`?, `controls`?, `createdAt`
- **ProfileUpdate**: `displayName`?, `preferredLanguage`?, `avatarKey`?, `interests`?, `schoolName`?, `classLevel`?, `board`?
- **SelfProfileCreate**: `displayName`, `preferredLanguage`?, `interests`?
- **SignupDetails**: `birthYear`, `birthMonth`, `locale`?, `acceptTerms`, `termsVersion`
- **SubjectOut**: `code`, `name`, `sortOrder`, `isCuriosity`
- **TimeLimitRange**: `min`, `max`, `required`
- **TopicHit**: `id`, `kind`, `code`, `subjectCode`, `title`, `description`, `classMin`, `classMax`, `status`, `score`
