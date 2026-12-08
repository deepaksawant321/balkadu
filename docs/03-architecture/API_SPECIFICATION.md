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

### activities

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| POST | `/api/v1/activities/attempts` | `AttemptSubmit` | 201 `AttemptResult` | public |
| POST | `/api/v1/activities/items/{item_id}/reports` | `ReportCreate` | 201 `ReportOut` | public |

### admin-analytics

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| GET | `/api/v1/admin/analytics/summary` | — | 200 `AnalyticsSummary` | public |

### admin-review

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| GET | `/api/v1/admin/cases` | — | 200 `CaseInbox` | public |
| POST | `/api/v1/admin/cases/{case_id}/acknowledge` | — | 200 `CaseOut` | public |
| POST | `/api/v1/admin/cases/{case_id}/close` | `CaseClose` | 200 `CaseOut` | public |
| GET | `/api/v1/admin/review/tasks` | — | 200 `ReviewQueue` | public |
| POST | `/api/v1/admin/review/tasks/{task_id}/claim` | — | 200 `ReviewTaskOut` | public |
| POST | `/api/v1/admin/review/tasks/{task_id}/decision` | `ReviewDecision` | 200 `ReviewTaskOut` | public |

### admin:content

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| POST | `/api/v1/admin/content/edges` | `EdgeCreate` | 204 — | staff |
| POST | `/api/v1/admin/content/edges/delete` | `EdgeCreate` | 204 — | staff |
| GET | `/api/v1/admin/content/journeys` | — | 200 `JourneyAdminRow[]` | staff |
| POST | `/api/v1/admin/content/journeys` | `JourneyCreate` | 201 `JourneyAdminView` | staff |
| GET | `/api/v1/admin/content/journeys/{journey_id}` | — | 200 `JourneyAdminView` | staff |
| POST | `/api/v1/admin/content/journeys/{journey_id}/publish` | `JourneyPublish` | 200 `JourneyAdminView` | staff |
| POST | `/api/v1/admin/content/journeys/{journey_id}/unpublish` | `JourneyUnpublish` | 200 `JourneyAdminView` | staff |
| POST | `/api/v1/admin/content/journeys/{journey_id}/versions` | `JourneyVersionCreate` | 201 `JourneyAdminView` | staff |
| GET | `/api/v1/admin/content/nodes` | — | 200 `NodeOut[]` | staff |
| POST | `/api/v1/admin/content/nodes` | `NodeCreate` | 201 `NodeDetail` | staff |
| GET | `/api/v1/admin/content/nodes/{node_id}` | — | 200 `NodeDetail` | staff |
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
| PUT | `/api/v1/profiles/{profile_id}/birth-date` | `BirthDateCorrection` | 200 `BirthDateCorrected` | account |
| POST | `/api/v1/profiles/{profile_id}/consent/withdraw` | — | 202 `DeletionScheduled` | account |
| GET | `/api/v1/profiles/{profile_id}/controls` | — | 200 `ControlsView` | account |
| PATCH | `/api/v1/profiles/{profile_id}/controls` | `ControlsUpdate` | 200 `ControlsView` | account |
| PUT | `/api/v1/profiles/{profile_id}/credential` | `LearnerCredentialSet` | 200 `LearnerCredentialOut` | account |
| POST | `/api/v1/profiles/{profile_id}/deletion/cancel` | — | 200 `ProfileOut` | account |
| GET | `/api/v1/profiles/{profile_id}/export` | — | 200 JSON | account |
| POST | `/api/v1/session/active-profile` | `ActiveProfileSet` | 204 — | any session |

### followups

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| GET | `/api/v1/profiles/{profile_id}/followups` | — | 200 `FollowupList` | public |
| GET | `/api/v1/studio/sessions/{session_id}/followups` | — | 200 `FollowupList` | public |
| POST | `/api/v1/studio/sessions/{session_id}/followups` | `FollowupRequest` | 201 `FollowupResult` | public |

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

### intelligence

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| GET | `/api/v1/profiles/{profile_id}/recommendations` | — | 200 `RecommendationsOut` | public |
| GET | `/api/v1/profiles/{profile_id}/skills` | — | 200 `SkillsOut` | public |

### platform

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| GET | `/api/health` | — | 200 JSON | public |

### reports

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| GET | `/api/v1/notifications/preferences` | — | 200 `WeeklyPreference` | public |
| PUT | `/api/v1/notifications/preferences` | `WeeklyPreference` | 200 `WeeklyPreference` | public |
| GET | `/api/v1/profiles/{profile_id}/dashboard` | — | 200 `LearnerDashboard` | public |
| GET | `/api/v1/profiles/{profile_id}/summary` | — | 200 `ChildSummary` | public |

### rewards

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| GET | `/api/v1/profiles/{profile_id}/rewards` | — | 200 `RewardsOut` | public |
| POST | `/api/v1/profiles/{profile_id}/rewards/badges/{code}/seen` | — | 204 — | public |
| PUT | `/api/v1/profiles/{profile_id}/rewards/goal` | `GoalUpdate` | 204 — | public |

### safety

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| POST | `/api/v1/reports` | `ProblemReport` | 201 `ReportAck` | public |

### studio

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| GET | `/api/v1/studio/catalogue` | — | 200 `JourneySummary[]` | public |
| GET | `/api/v1/studio/jobs/{job_id}` | — | 200 `JobOut` | public |
| GET | `/api/v1/studio/jobs/{job_id}/events` | — | 200 — | public |
| POST | `/api/v1/studio/journeys` | `JourneyRequest` | 200 JSON | public |
| GET | `/api/v1/studio/journeys/{journey_id}` | — | 200 `JourneyView` | public |
| GET | `/api/v1/studio/sessions` | — | 200 `SessionOut[]` | public |
| POST | `/api/v1/studio/sessions` | `SessionStart` | 201 `SessionOut` | public |
| GET | `/api/v1/studio/sessions/{session_id}` | — | 200 `SessionOut` | public |
| PATCH | `/api/v1/studio/sessions/{session_id}` | `SessionUpdate` | 200 `SessionOut` | public |

### time

| Method | Path | Request | Success | Access |
|---|---|---|---|---|
| POST | `/api/v1/time/extend` | `ExtendRequest` | 200 `TimeStatus` | public |
| POST | `/api/v1/time/heartbeat` | `Heartbeat` | 200 `TimeStatus` | public |
| GET | `/api/v1/time/status` | — | 200 `TimeStatus` | public |

## Schemas

- **AccountOut**: `id`, `locale`, `phoneMasked`, `isStaff`
- **ActiveProfileSet**: `profileId`, `childMode`?
- **AnalyticsSummary**: `periodStart`, `periodEnd`, `events`, `totals`, `activeLearners`, `returningLearners`
- **AnsweredItem**: `itemId`, `attempts`, `finished`, `correct`
- **AttemptResult**: `attemptId`, `itemId`, `attemptNo`, `correct`, `finished`, `triesLeft`, `reveal`, `correctAnswer`, `explanation`, `practiceOnly`, `grading`, `xpAwarded`?, `mastery`?, `badges`?
- **AttemptSubmit**: `sessionId`, `itemId`, `attemptNo`, `response`, `hintsUsed`?, `timeMs`?, `answeredAt`
- **BadgeOut**: `code`, `title`, `description`, `artKey`, `earned`, `awardedAt`, `seen`
- **Bar**: `label`, `parts`, `filled`
- **BarModel**: `template`, `bars`, `caption`
- **BirthDateCorrected**: `profile`, `correctionsLeft`, `bandChanged`
- **BirthDateCorrection**: `birthYear`, `birthMonth`
- **BoardOut**: `code`, `name`
- **BoardTag**: `boardCode`, `classLevel`, `chapterRef`?
- **CaseClose**: `resolution`
- **CaseInbox**: `cases`, `counts`, `overdue`
- **CaseOut**: `id`, `source`, `priority`, `category`, `status`, `targetType`, `targetId`, `description`, `openedAt`, `slaDueAt`, `overdue`, `acknowledgedAt`, `closedAt`, `resolution`, `assignedTo`
- **ChildProfileCreate**: `displayName`, `birthYear`, `birthMonth`, `preferredLanguage`?, `accessMode`?, `schoolName`?, `classLevel`?, `board`?, `avatarKey`?, `interests`?, `consent`
- **ChildSummary**: `profileId`, `displayName`, `band`, `periodStart`, `periodEnd`, `masteredThisPeriod`, `masteredTotal`, `inProgress`, `journeysCompletedPeriod`, `journeysCompletedTotal`, `dailyMinutes`, `topicsExplored`, `followupsUsedPeriod`, `safetyFlagsPeriod`, `needsHelp`
- **ComparisonTable**: `template`, `columns`, `rows`, `caption`
- **ConsentGrant**: `noticeId`, `purposes`, `declaration`
- **ConsentNoticeOut**: `id`, `version`, `language`, `purposes`
- **ControlCaps**: `band`, `timeLimit`, `maxFollowupsPerDay`, `generationsAllowed`, `maxGenerationsPerDay`, `conversationReviewAvailable`, `blockableCategories`
- **ControlsOut**: `dailyTimeLimitMin`, `aiFollowupsPerDay`, `generationsEnabled`, `generationsPerDay`, `blockedCategories`, `conversationReview`, `weeklyEmail`
- **ControlsUpdate**: `dailyTimeLimitMin`?, `aiFollowupsPerDay`?, `generationsEnabled`?, `generationsPerDay`?, `blockedCategories`?, `conversationReview`?, `weeklyEmail`?
- **ControlsView**: `controls`, `caps`, `updatedAt`
- **DailyXp**: `earned`, `cap`
- **DayCount**: `date`, `count`
- **DayMinutes**: `date`, `minutes`
- **DeletionScheduled**: `subjectId`, `graceUntil`
- **DeviceOut**: `id`, `createdAt`, `lastUsedAt`, `thisDevice`
- **EdgeCreate**: `fromNode`, `toNode`, `relation`, `weight`?
- **ExplainBackPrompt**: `type`?, `question`, `rubricKeyIdeas`, `exemplarAnswer`, `difficulty`
- **ExplanationCard**: `heading`, `body`, `example`?, `keyTerms`?
- **ExtendRequest**: `pin`, `minutes`
- **FillBlankItem**: `type`, `sentence`, `answerKind`, `accepted`, `tolerance`?, `unit`?, `mathCheck`?, `hints`?, `explanation`, `difficulty`
- **FlashcardItem**: `type`, `front`, `back`, `difficulty`
- **Flowchart**: `template`, `steps`, `caption`
- **FollowupList**: `followups`, `usedToday`, `limit`
- **FollowupOut**: `id`, `step`, `question`, `answer`, `status`, `allowanceConsumed`, `createdAt`
- **FollowupRequest**: `step`, `mode`?, `question`?
- **FollowupResult**: `followup`, `message`, `helplines`?, `usedToday`, `limit`
- **GenerationQueued**: `resolution`, `jobId`, `status`, `allowanceRemaining`
- **GoalUpdate**: `target`
- **GradingOut**: `score`, `counted`, `label`, `strengths`, `improvement`, `support`?
- **Heartbeat**: `seconds`
- **Helpline**: `name`, `number`
- **I18nText**: `en`, `hi`?, `mr`?
- **ItemView**: `id`, `position`, `type`, `difficulty`, `prompt`, `hints`, `scored`
- **JobOut**: `id`, `status`, `journeyId`, `guidedMode`, `failureCode`, `message`, `suggestions`, `understand`, `allowanceRefunded`
- **JourneyAdminRow**: `id`, `nodeId`, `title`, `language`, `band`, `difficulty`, `source`, `status`, `currentVersion`, `requestCount`
- **JourneyAdminView**: `id`, `nodeId`, `title`, `language`, `band`, `difficulty`, `source`, `status`, `currentVersion`, `requestCount`, `publishedAt`, `versions`, `latestContent`
- **JourneyContent**: `title`, `learningObjective`, `hook`, `cards`, `visuals`?, `items`, `createPrompt`?, `recap`, `estimatedMinutes`
- **JourneyCreate**: `nodeId`, `language`, `ageBand`, `difficulty`, `content`
- **JourneyPublish**: `version`
- **JourneyRequest**: `nodeId`?, `topic`?
- **JourneySummary**: `id`, `nodeId`, `title`, `language`, `band`, `difficulty`, `estimatedMinutes`, `aiLabel`, `languageFallback`?
- **JourneyUnpublish**: `reason`
- **JourneyVersionCreate**: `content`
- **JourneyVersionInfo**: `version`, `createdAt`, `aiMade`
- **JourneyView**: `id`, `nodeId`, `title`, `language`, `band`, `difficulty`, `estimatedMinutes`, `aiLabel`, `languageFallback`?, `version`, `learningObjective`, `steps`, `items`
- **KeyTerm**: `term`, `definition`
- **LabelledDiagram**: `template`, `base`, `labels`, `caption`
- **LearnerCredentialOut**: `username`, `kind`
- **LearnerCredentialSet**: `secret`, `username`?
- **LearnerDashboard**: `rewards`, `skills`, `skillCounts`, `recentJourneys`, `topicsExplored`
- **LearnerLogin**: `username`, `secret`
- **LearnerLoginResult**: `profileId`, `mustChangePassword`
- **LevelOut**: `level`, `xpIntoLevel`, `xpForNext`
- **LoginResult**: `account`, `isNew`
- **MatchingItem**: `type`, `instruction`, `pairs`, `hints`?, `explanation`, `difficulty`
- **MatchingPair**: `left`, `right`
- **McqItem**: `type`, `stem`, `options`, `correctIndex`, `distractorRationales`?, `hints`?, `explanation`, `mathCheck`?, `difficulty`
- **MeOut**: `kind`, `account`, `learnerProfileId`, `activeProfileId`, `childMode`
- **NeedsHelp**: `skillId`, `title`, `score`, `sessions`, `suggestedJourneyId`
- **NodeCreate**: `kind`, `code`?, `subjectCode`?, `title`, `description`?, `classMin`?, `classMax`?, `parentId`?, `status`?, `categories`?
- **NodeDetail**: `id`, `kind`, `code`, `subjectCode`, `title`, `description`, `classMin`, `classMax`, `status`, `categories`?, `effectiveCategories`?, `parent`, `children`, `prerequisites`, `boardTags`
- **NodeOut**: `id`, `kind`, `code`, `subjectCode`, `title`, `description`, `classMin`, `classMax`, `status`, `categories`?, `effectiveCategories`?
- **NodeUpdate**: `title`?, `description`?, `classMin`?, `classMax`?, `status`?, `categories`?
- **NumberLine**: `template`, `min`, `max`, `step`, `marks`?, `highlight`?, `caption`
- **OtpRequest**: `phone`
- **OtpRequestResult**: `status`?, `resendAfterSeconds`
- **OtpVerify**: `phone`, `code`, `signup`?, `cancelDeletion`?
- **PasswordChange**: `current`, `new`
- **PinSet**: `pin`
- **PinVerify**: `pin`
- **ProblemReport**: `targetType`, `targetId`, `category`, `description`?, `profileId`?
- **ProfileOut**: `id`, `kind`, `displayName`, `band`, `preferredLanguage`, `avatarKey`, `accessMode`, `status`, `schoolName`, `classLevel`, `board`, `interests`, `username`?, `controls`?, `createdAt`
- **ProfileUpdate**: `displayName`?, `preferredLanguage`?, `avatarKey`?, `interests`?, `schoolName`?, `classLevel`?, `board`?
- **RecentJourney**: `sessionId`, `journeyId`, `title`, `status`, `startedAt`, `completedAt`, `itemsScored`, `itemsCorrect`
- **Recommendation**: `type`, `priority`, `reasonCode`, `params`, `nodeId`?, `journeyId`?, `sessionId`?, `subjectCode`?
- **RecommendationsOut**: `recommendations`
- **ReportAck**: `caseId`, `created`
- **ReportCreate**: `sessionId`
- **ReportOut**: `caseId`
- **Resolution**: `resolution`, `journey`, `alternatives`, `guidedMode`?
- **ReviewDecision**: `decision`, `notes`?
- **ReviewQueue**: `tasks`, `counts`
- **ReviewTaskOut**: `id`, `journeyId`, `journeyVersion`, `title`, `band`, `language`, `source`, `confidence`, `reason`, `priority`, `status`, `assignedTo`, `createdAt`, `decisionNotes`
- **RewardsOut**: `xpTotal`, `level`, `dailyXp`, `weeklyGoal`, `badges`, `streak`
- **SelfProfileCreate**: `displayName`, `preferredLanguage`?, `interests`?
- **SessionOut**: `id`, `journeyId`, `journeyVersion`, `journeyTitle`, `origin`, `currentStep`, `currentItem`, `status`, `itemsScored`, `itemsCorrect`, `startedAt`, `lastActivityAt`, `completedAt`, `journeyAvailable`, `answered`?, `xpAwarded`?, `badges`?
- **SessionStart**: `journeyId`, `origin`?
- **SessionUpdate**: `currentStep`?, `currentItem`?, `status`?
- **SignupDetails**: `birthYear`, `birthMonth`, `locale`?, `acceptTerms`, `termsVersion`
- **SkillMastery**: `skillId`, `title`, `subjectCode`, `classMin`, `classMax`, `score`, `state`, `evidenceCount`, `distinctDays`, `masteredAt`, `lastEvidenceAt`, `nextReviewOn`, `targetDifficulty`
- **SkillRef**: `skillId`, `title`
- **SkillsOut**: `skills`, `counts`
- **StepView**: `kind`, `hook`?, `cards`?, `visuals`?, `itemPositions`?, `recap`?
- **StreakOut**: `currentDays`, `longestDays`
- **SubjectOut**: `code`, `name`, `sortOrder`, `isCuriosity`
- **Support**: `message`, `helplines`
- **TimeLimitRange**: `min`, `max`, `required`
- **TimeStatus**: `limitMinutes`, `usedSeconds`, `extraSeconds`, `remainingSeconds`, `windDown`, `limitReached`
- **Timeline**: `template`, `events`, `caption`
- **TimelineEvent**: `when`, `what`
- **TopicHit**: `id`, `kind`, `code`, `subjectCode`, `title`, `description`, `classMin`, `classMax`, `status`, `categories`?, `effectiveCategories`?, `score`
- **Visual**: `spec`, `notice`
- **WeeklyGoalOut**: `weekStart`, `target`, `achieved`, `met`
- **WeeklyPreference**: `weeklyReport`
