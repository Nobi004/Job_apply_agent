# Job Apply Agent

## Personalized Job Discovery & Real-User MVP Completion Plan

**Project:** `Job_apply_agent`\
**Repository:** `Nobi004/Job_apply_agent`\
**Target Release:** `v0.2.0 — Real User MVP`\
**Document Type:** Engineering / Product Implementation Specification\
**Status:** Active\
**Primary Goal:** Convert the existing job-search automation system into a genuinely personalized AI job discovery agent suitable for controlled real-user testing.

---

# 1. Executive Objective

The current system already provides most of the fundamental infrastructure required for a job-application assistant:

- Multi-source job discovery
- Job aggregation
- Deduplication
- Job scoring
- Resume generation
- Cover-letter generation
- Database persistence
- Telegram integration
- Dashboard
- Application preparation
- Docker deployment
- CI/CD
- PostgreSQL support

The next MVP milestone should **not** be another large architectural rewrite.

Instead, the focus should be:

> Build a reliable, personalized, scheduled job-discovery loop that continuously learns what a user wants and delivers only the most relevant opportunities.

The system should move from:

```text
Global Search Configuration
        ↓
Search Jobs
        ↓
Score Jobs
        ↓
Send Telegram
```

to:

```text
USER PROFILE
     ↓
CAREER PREFERENCES
     ↓
SEARCH STRATEGY
     ↓
SCHEDULED SEARCH
     ↓
MULTI-SOURCE DISCOVERY
     ↓
NORMALIZATION
     ↓
DEDUPLICATION
     ↓
PERSONALIZED MATCHING
     ↓
NOVELTY / QUALITY FILTER
     ↓
RANKING
     ↓
PERSONALIZED DIGEST
     ↓
TELEGRAM
     ↓
DASHBOARD
     ↓
USER FEEDBACK
     ↓
PROFILE / SEARCH STRATEGY IMPROVEMENT
```

This is the core product loop of the MVP.

---

# 2. MVP Product Definition

## Job Apply Agent v0.2

### Product statement

> Job Apply Agent is a personalized AI career agent that periodically discovers relevant jobs across multiple sources, ranks them according to an individual's career goals and preferences, prepares application materials, notifies the user through their preferred channel, and tracks the application lifecycle.

The MVP should answer one fundamental question:

> "Can a real job seeker connect their profile once and reliably receive a small number of genuinely useful job opportunities every day or every two days?"

If the answer is yes, the product has a real MVP.

---

# 3. Current Baseline

The current repository already has a functioning discovery pipeline.

The existing `JobAggregator` concurrently searches multiple remote and Bangladesh sources.

The current system also performs:

```text
Search
  ↓
Deduplicate
  ↓
Filter applied
  ↓
Score
  ↓
Save
  ↓
Generate resume
  ↓
Generate cover letter
  ↓
Telegram notification
```

The current main orchestration is implemented in `src/main.py`.

The current scoring implementation already considers:

- Target role
- Job title
- Job description
- Broad technologies
- User skills
- Remote status

with a 0–100 score.

This means the MVP does **not** need to invent job matching from scratch.

It needs to evolve the existing implementation into a **personalized search system**.

---

# 4. MVP Scope

## IN SCOPE

### Core

- Multi-user profile
- Personalized search preferences
- Personalized job keywords
- Personalized location preferences
- Personalized remote/hybrid/on-site preferences
- Personalized salary preferences
- Personalized experience-level preferences
- Personalized company preferences
- Personalized industry preferences
- Scheduled searches
- Daily or every-two-day search frequency
- Per-user search execution
- Search history
- Job history
- Previously seen-job filtering
- Personalized ranking
- Job novelty detection
- Personalized Telegram notification
- Daily/every-two-day digest
- User feedback
- Save / ignore functionality
- Application preparation
- Application tracking
- Dashboard integration
- Search telemetry
- Failure handling
- Retry handling
- Security hardening

---

# 5. Explicitly OUT OF SCOPE

Do NOT block the MVP on:

- React rewrite
- Microservices
- Kubernetes
- Mobile application
- Autonomous browser agent
- Fully autonomous application submission
- Billing
- Enterprise authentication
- OAuth everywhere
- Multi-agent architecture
- Fine-tuning an LLM
- Complex reinforcement learning
- Vector database redesign
- Advanced recommendation research
- Enterprise-scale infrastructure

The MVP should remain:

```text
Reliable
Personalized
Scheduled
Useful
Observable
Safe
```

---

# 6. The New Core Concept

## Personalized Search Cycle

Every user gets an independent search cycle.

Example:

```text
User A
Search frequency: Every day
Search time: 09:00
Timezone: Asia/Dhaka
Target roles:
    AI Engineer
    ML Engineer
    GenAI Engineer

Location:
    Bangladesh
    Remote

Minimum score:
    70

Sources:
    LinkedIn
    YC
    Wellfound
    Remotive
    RemoteOK

Preferred technologies:
    Python
    PyTorch
    TensorFlow
    Django
    LLM
```

Another user might have:

```text
User B
Search frequency: Every 2 days
Search time: 18:00
Timezone: Europe/London
Target roles:
    Backend Engineer
    Django Developer

Location:
    UK
    Remote

Minimum score:
    80

Preferred technologies:
    Python
    Django
    PostgreSQL
```

The system must not run one universal search configuration.

---

# 7. Personalized Search Profile

Create a dedicated user career profile.

Recommended conceptual structure:

```json
{
  "user_id": "...",

  "career": {
    "target_roles": [],
    "seniority": [],
    "years_experience": 0,
    "industries": [],
    "employment_types": []
  },

  "skills": {
    "primary": [],
    "secondary": [],
    "learning": [],
    "avoid": []
  },

  "location": {
    "countries": [],
    "cities": [],
    "remote": true,
    "hybrid": true,
    "onsite": false
  },

  "compensation": {
    "minimum": null,
    "preferred": null,
    "currency": "USD"
  },

  "companies": {
    "preferred": [],
    "excluded": []
  },

  "search": {
    "keywords": [],
    "sources": [],
    "minimum_match_score": 70,
    "max_results": 10
  },

  "schedule": {
    "enabled": true,
    "frequency": "daily",
    "time": "09:00",
    "timezone": "Asia/Dhaka"
  },

  "notifications": {
    "telegram": true,
    "digest": true
  }
}
```

This should become the source of truth for personalized search.

---

# 8. Search Frequency

The MVP should support two primary frequencies:

```text
daily
every_2_days
```

Do not initially support arbitrary cron expressions from users.

Instead:

```text
Daily
Every 2 days
```

This keeps the product simple and predictable.

---

# 9. Scheduling Architecture

## Recommended architecture

The scheduler should trigger a generic search worker.

```text
Scheduler
    ↓
Find users whose search is due
    ↓
Create SearchRun
    ↓
Execute user-specific search
    ↓
Store results
    ↓
Rank results
    ↓
Generate notification
    ↓
Send Telegram
    ↓
Record result
```

The scheduler itself should NOT contain job-search logic.

Bad:

```python
scheduler -> scraper -> scorer -> telegram
```

Better:

```python
scheduler
    ↓
SearchService(user_id)
```

Then:

```python
SearchService
    ↓
SearchStrategy
    ↓
Aggregator
    ↓
Deduplicator
    ↓
PersonalizedScorer
    ↓
Ranker
    ↓
NotificationService
```

---

# 10. Search Run Model

Introduce the concept of a `SearchRun`.

Each execution should have a unique ID.

Example:

```text
search_run_id
user_id
started_at
completed_at
status
sources_attempted
sources_succeeded
jobs_discovered
jobs_after_dedup
jobs_after_history_filter
jobs_matched
jobs_notified
error_message
```

Possible statuses:

```text
scheduled
running
completed
partial
failed
cancelled
```

This is important for debugging real users.

---

# 11. Search History

The system must remember what it has already shown the user.

Current database functionality already tracks jobs and applications, but the MVP should evolve this into explicit search/history semantics. The existing jobs database already contains useful fields such as URL, company, source, match score, application status, timestamps, and resume/cover-letter paths.

Add concepts for:

```text
first_seen_at
last_seen_at
times_seen
times_notified
last_notified_at
user_id
```

Potentially:

```text
job_user_state
```

Example:

```text
job_user_state
--------------------------
id
user_id
job_id
first_seen_at
last_seen_at
times_seen
last_notified_at
saved
ignored
opened
applied
```

This separates:

```text
GLOBAL JOB
```

from:

```text
USER'S RELATIONSHIP WITH JOB
```

This becomes important when multiple users use the product.

---

# 12. Job Novelty

A major differentiating feature should be:

## "Only notify me about jobs worth seeing."

Do not notify users about the same job repeatedly.

The system should classify opportunities as:

```text
NEW
SEEN
PREVIOUSLY_NOTIFIED
SAVED
IGNORED
APPLIED
CLOSED
```

Notification priority:

```text
NEW + HIGH MATCH
        ↓
NEW + MEDIUM MATCH
        ↓
NEW + LOW MATCH
        ↓
Previously seen
        ↓
Ignored
```

Only the first two categories should normally trigger Telegram notifications.

---

# 13. Personalized Search Strategy

Do not simply pass the user's keywords directly into every scraper.

Construct a search strategy.

Example:

```text
Target role:
AI Engineer

Primary search terms:
AI Engineer
ML Engineer
Machine Learning Engineer

Expansion terms:
Generative AI
LLM
RAG
AI Agent
Computer Vision
NLP

Technology terms:
Python
PyTorch
TensorFlow
Django
FastAPI

Career preference:
Remote

Location:
Bangladesh
Global Remote
```

The search strategy can therefore become:

```python
SearchStrategy.build(profile)
```

returning:

```python
{
    "primary_keywords": [...],
    "expanded_keywords": [...],
    "locations": [...],
    "remote": True,
    "sources": [...],
}
```

---

# 14. Search Query Expansion

The MVP can use deterministic query expansion first.

Example:

```text
AI Engineer
```

becomes:

```text
AI Engineer
ML Engineer
Machine Learning Engineer
Applied AI Engineer
Generative AI Engineer
LLM Engineer
AI/ML Engineer
```

Later, an LLM can dynamically generate search queries.

Do not make the LLM mandatory for the first MVP.

---

# 15. Personalized Matching v2

The current scorer is a useful baseline, but it should become more structured.

Current scoring roughly consists of:

```text
Role match
+
Technology match
+
Skill match
+
Remote bonus
```



For MVP v2 use:

```text
Role Fit             30%
Skill Fit            25%
Experience Fit       15%
Location Fit         10%
Technology Fit       10%
Company Preference    5%
Salary Fit            5%
```

Example:

```text
AI Engineer
Role Fit:          30/30
Skill Fit:         22/25
Experience Fit:    10/15
Location Fit:      10/10
Technology Fit:     8/10
Company Fit:        5/5
Salary Fit:         3/5

TOTAL:             88/100
```

---

# 16. Match Explanation

Every high-quality job should have an explanation.

Example:

```text
Why this job matches you

88% Match

✓ Python matches your primary skill
✓ PyTorch matches your preferred stack
✓ Role matches AI Engineer target
✓ Remote position matches your preference
✓ LLM experience is relevant
⚠ Kubernetes is requested but not listed in your profile
```

This is much more valuable than simply:

```text
Match Score: 88%
```

---

# 17. Skill Gap Detection

For each job:

```text
Required skills
        ↓
User skills
        ↓
Intersection
        ↓
Missing skills
```

Example:

```text
Matched:
Python
PyTorch
Docker
LLM

Missing:
Kubernetes
AWS Bedrock
Ray
```

Classify:

```text
critical_gap
moderate_gap
minor_gap
```

This can later drive learning recommendations.

---

# 18. Job Ranking

After scoring, do not simply sort by match score.

Use:

```text
Final Rank =
    Match Score
    + Freshness
    + Novelty
    + User Preference
    + Company Preference
    - Repetition Penalty
    - Ignore Penalty
```

Conceptually:

```text
FinalScore =
    0.70 * MatchScore
  + 0.10 * Freshness
  + 0.10 * PreferenceScore
  + 0.10 * NoveltyScore
```

Keep this deterministic for MVP.

---

# 19. Daily Search Result Limit

Do not overwhelm the user.

Recommended default:

```text
Search 100–500 jobs
        ↓
Deduplicate
        ↓
Score
        ↓
Rank
        ↓
Return top 5–10
```

Telegram should ideally contain:

```text
Top 5
```

not:

```text
44 jobs
```

The dashboard can contain the complete result set.

---

# 20. Personalized Telegram Digest

The notification should become a personalized digest.

Example:

```text
🤖 Your Job Search — Today

I found 127 opportunities.

After filtering:
• 31 relevant
• 12 strong matches
• 6 new opportunities worth your attention

🔥 Top Matches

1. Senior AI Engineer
   Company: Example AI
   Match: 92%

   Why:
   ✓ Python
   ✓ PyTorch
   ✓ LLM
   ✓ Remote

   [View Job]
   [Prepare Application]

2. ML Engineer
   Company: Example Labs
   Match: 87%

   ...

📊 Search Summary

Sources checked: 7
Jobs discovered: 127
Duplicates removed: 41
Already seen: 55
New matches: 12
Sent: 6
```

The message should be concise.

The dashboard contains the details.

---

# 21. Telegram Interaction

Telegram should become an interaction channel, not just a notification channel.

MVP buttons:

```text
[View Job]
[Save]
[Ignore]
[Prepare Application]
[Open Dashboard]
```

Optional:

```text
[Why this match?]
```

This creates a feedback loop.

---

# 22. User Feedback

Every interaction should become useful data.

Track:

```text
opened
saved
ignored
applied
dismissed
```

Example:

```text
User repeatedly saves:

LLM Engineer
AI Agent Engineer
Applied AI Engineer
```

The system can eventually infer:

```text
LLM / Agent roles are highly preferred.
```

Do not implement complex machine learning personalization yet.

Start with behavioral statistics.

---

# 23. Search Personalization Loop

The long-term architecture should become:

```text
Profile
   ↓
Search
   ↓
Recommendations
   ↓
User Interaction
   ↓
Feedback
   ↓
Preference Signals
   ↓
Improved Ranking
   ↓
Next Search
```

This is the foundation of the product's defensibility.

---

# 24. User Preference Signals

Track:

```text
Role preference
Skill preference
Company preference
Location preference
Remote preference
Salary preference
Source preference
Seniority preference
```

Example:

```text
Role preference:
AI Engineer       +0.9
ML Engineer       +0.8
Data Scientist    +0.4

Location:
Remote            +1.0
Dhaka             +0.8
Other Bangladesh  +0.3

Company:
Startup           +0.8
Enterprise        +0.5
```

These values should eventually influence ranking.

---

# 25. Scheduling Requirements

Each user must have:

```text
enabled
frequency
time
timezone
last_run_at
next_run_at
```

Example:

```text
enabled = true
frequency = daily
time = 09:00
timezone = Asia/Dhaka

last_run_at:
2026-09-05 09:00

next_run_at:
2026-09-06 09:00
```

For:

```text
frequency = every_2_days
```

calculate:

```text
next_run_at = last_run_at + 2 days
```

Do not rely exclusively on:

```text
"run every 48 hours"
```

because users expect a stable local-time schedule.

---

# 26. Timezone Handling

Timezone must belong to the user.

Never assume server timezone.

Example:

```text
User A
Asia/Dhaka
09:00

User B
Europe/London
09:00

User C
America/New_York
09:00
```

The scheduler must calculate due jobs in UTC internally while respecting the user's local timezone.

---

# 27. Scheduler Design

Recommended abstraction:

```text
src/scheduler/
    __init__.py
    scheduler.py
    job_scheduler.py
    models.py
```

Potential API:

```python
scheduler.start()

scheduler.stop()

scheduler.register_user(user_id)

scheduler.disable_user(user_id)

scheduler.get_due_users()
```

But the scheduler should remain thin.

Actual execution:

```python
await search_service.run_for_user(user_id)
```

---

# 28. Search Service

Introduce:

```text
src/search/service.py
```

Conceptually:

```python
class PersonalizedSearchService:

    async def run_for_user(self, user_id):
        profile = load_user_profile(user_id)

        strategy = build_search_strategy(profile)

        jobs = await aggregator.search(strategy)

        jobs = normalize(jobs)
        jobs = deduplicate(jobs)

        jobs = remove_previously_seen(user_id, jobs)

        scored = score_for_user(profile, jobs)

        ranked = rank_jobs(profile, scored)

        save_results(user_id, ranked)

        notification = build_digest(profile, ranked)

        await notify_user(user_id, notification)

        record_search_run(...)
```

This becomes the central application service.

---

# 29. Refactor `main.py`

The current `run_daily()` is doing too much orchestration itself.

Move toward:

```python
async def run_daily():
    users = get_due_users()

    for user in users:
        await search_service.run_for_user(user.id)
```

The important distinction:

### OLD

```text
run_daily()
    ↓
global config
    ↓
global search
```

### NEW

```text
scheduler
    ↓
users
    ↓
user-specific SearchService
```

---

# 30. Database Evolution

Recommended entities:

```text
users
profiles
search_preferences
notification_preferences
search_schedules
search_runs
jobs
user_jobs
applications
application_events
```

Minimum MVP tables:

```text
users
profiles
search_schedules
jobs
user_jobs
search_runs
applications
```

---

# 31. User / Profile Separation

Do not store all user data inside `settings.json`.

The current configuration system loads a global `settings.json` and `user_data.json`.

That is acceptable for a single-user prototype.

It is not sufficient for a multi-user product.

Move toward:

```text
Environment
    ↓
System Configuration

Database
    ↓
User Configuration
```

System:

```text
DATABASE_URL
TELEGRAM_BOT_TOKEN
APIFY_TOKEN
LLM_API_KEY
```

User:

```text
name
email
skills
target roles
locations
schedule
telegram_chat_id
preferences
```

---

# 32. Security — P0

Before real-user testing:

## Remove credentials from repository configuration.

The current configuration contains sensitive service credentials.

Immediate actions:

```text
1. Rotate Telegram bot credentials.
2. Rotate Apify credentials.
3. Remove secrets from tracked configuration.
4. Add environment-variable loading.
5. Verify .gitignore.
6. Check Git history for exposed credentials.
7. Never send credentials to frontend.
```

Recommended:

```text
.env
```

for local development.

Production:

```text
Render Environment Variables
```

or equivalent secrets manager.

---

# 33. Personalized Telegram Identity

Since personalized Telegram connection is already being implemented, the architecture should associate:

```text
user_id
    ↓
telegram_chat_id
```

Do NOT make Telegram a global configuration.

Instead:

```text
User
 ├── Profile
 ├── Search Schedule
 ├── Notification Preferences
 └── Telegram Connection
```

A user should be able to:

```text
Connect Telegram
Disconnect Telegram
Test Telegram
Enable notifications
Disable notifications
Change notification frequency
```

---

# 34. Notification Preferences

Recommended MVP:

```text
job_alerts
daily_digest
high_match_only
minimum_score
max_jobs_per_digest
quiet_hours
```

Example:

```json
{
  "job_alerts": true,
  "daily_digest": true,
  "high_match_only": true,
  "minimum_score": 75,
  "max_jobs_per_digest": 5
}
```

---

# 35. Failure Handling

A scheduled search must not fail completely because one scraper fails.

Current aggregation already uses asynchronous execution and tolerates individual scraper exceptions.

Keep this behavior.

Example:

```text
LinkedIn       SUCCESS
Wellfound      SUCCESS
YC WAS         SUCCESS
RemoteOK       ERROR
Remotive       SUCCESS
Facebook       ERROR
```

Overall result:

```text
PARTIAL SUCCESS
```

Telegram:

```text
Search completed.

5/7 sources available.
2 sources temporarily failed.

I still found 8 relevant opportunities.
```

---

# 36. Retry Strategy

Each source should support:

```text
timeout
retry count
backoff
failure logging
```

Recommended MVP:

```text
Timeout: 30 sec
Retries: 2
Backoff: exponential
```

Do not retry indefinitely.

---

# 37. Observability

Every search cycle should produce structured logs.

Example:

```text
SEARCH_RUN_START
user_id=...
run_id=...

SOURCE_START
source=linkedin

SOURCE_COMPLETE
source=linkedin
jobs=32
duration=8.2s

MATCHING_COMPLETE
jobs=127
matched=14

NOTIFICATION_SENT
telegram=true
jobs=5

SEARCH_RUN_COMPLETE
duration=31.4s
```

This becomes extremely important when real users report:

> "I didn't receive today's jobs."

---

# 38. Search Metrics

Track:

```text
search_runs
jobs_discovered
jobs_deduplicated
jobs_seen_before
jobs_new
jobs_matched
jobs_notified
jobs_opened
jobs_saved
jobs_ignored
applications_started
applications_submitted
```

---

# 39. Product Metrics

The MVP should answer:

### Discovery quality

```text
Average match score
New jobs per search
Relevant jobs per search
```

### User engagement

```text
Telegram open rate
Job open rate
Save rate
Ignore rate
```

### Application effectiveness

```text
Application start rate
Application completion rate
Interview rate
Offer rate
```

---

# 40. Search Quality KPI

The most important early metric should be:

## Relevant Job Rate

```text
Relevant Jobs
-------------------
Notified Jobs
```

Example:

```text
8 relevant jobs
10 notified jobs

= 80% relevance
```

Target:

```text
>70% initially
>80% after iteration
```

Do not optimize only for the number of jobs found.

Optimize for:

> useful jobs found.

---

# 41. Notification Quality

Another important metric:

```text
User interaction rate
=
opened + saved + applied
------------------------
notified
```

If the system sends:

```text
100 jobs
```

and users interact with:

```text
3
```

the system is failing even if discovery is technically successful.

---

# 42. Real User MVP Journey

The complete user journey should become:

```text
LANDING PAGE
     ↓
CREATE ACCOUNT
     ↓
PROFILE SETUP
     ↓
TARGET ROLES
     ↓
SKILLS
     ↓
LOCATION
     ↓
REMOTE / HYBRID
     ↓
SALARY
     ↓
SEARCH FREQUENCY
     ↓
CONNECT TELEGRAM
     ↓
TEST CONNECTION
     ↓
ACTIVATE JOB SEARCH
     ↓
WAIT
     ↓
SCHEDULED SEARCH
     ↓
JOB DISCOVERY
     ↓
PERSONALIZED RANKING
     ↓
TELEGRAM DIGEST
     ↓
OPEN JOB
     ↓
JOB INTELLIGENCE
     ↓
PREPARE APPLICATION
     ↓
USER REVIEWS
     ↓
USER APPLIES
     ↓
TRACK APPLICATION
```

This is the MVP.

---

# 43. Frontend MVP Screens

Only build the screens necessary for this journey.

## `/`

Landing page.

## `/onboarding`

Profile setup.

## `/dashboard`

Overview.

## `/jobs`

All recommended jobs.

## `/jobs/<id>`

Job intelligence.

## `/applications`

Application tracking.

## `/applications/<id>`

Application workspace.

## `/profile`

Career preferences.

## `/settings`

Schedule + Telegram + notifications.

---

# 44. Dashboard

Dashboard should show:

```text
Good morning, Mahmudun.

Your next search:
Tomorrow at 09:00

Last search:
Today at 09:02

This week:

127 jobs discovered
32 strong matches
14 jobs opened
5 saved
3 applications
```

Then:

```text
🔥 Recommended Jobs
```

Top 5 opportunities.

---

# 45. Search Settings UI

User should be able to configure:

### Target roles

```text
AI Engineer
ML Engineer
LLM Engineer
```

### Locations

```text
Bangladesh
Remote
Europe
```

### Work model

```text
Remote
Hybrid
On-site
```

### Frequency

```text
Every day
Every 2 days
```

### Time

```text
09:00
```

### Timezone

```text
Asia/Dhaka
```

### Minimum match

```text
70%
```

---

# 46. Search Now Button

Even with scheduling, users need:

```text
[Search Now]
```

This should trigger an immediate personalized search.

It should use the exact same service:

```python
search_service.run_for_user(user_id)
```

Do not duplicate search logic.

---

# 47. Scheduled vs Manual Search

Both must use:

```text
PersonalizedSearchService
```

### Scheduled

```text
Scheduler
 ↓
SearchService
```

### Manual

```text
Dashboard
 ↓
API
 ↓
SearchService
```

This guarantees identical behavior.

---

# 48. Application Preparation

The current system already generates tailored resumes and cover letters. The resume generator dynamically tailors the title, summary and skills and converts generated documents to PDF.

Keep this functionality.

Improve only the UX:

```text
Job
 ↓
Prepare Application
 ↓
Generate Resume
 ↓
Generate Cover Letter
 ↓
Preview
 ↓
Open Application
```

---

# 49. Application Automation Boundary

For MVP:

```text
Agent prepares
User submits
Agent tracks
```

Not:

```text
Agent autonomously submits everywhere
```

The existing `auto_apply.py` is currently better understood as application preparation/form assistance rather than unrestricted autonomous browser submission.

Keep that boundary.

---

# 50. Application State Machine

Use:

```text
discovered
    ↓
matched
    ↓
saved
    ↓
preparing
    ↓
ready
    ↓
applied
    ↓
assessment
    ↓
interview
    ↓
offer
```

Alternative exits:

```text
rejected
withdrawn
expired
```

---

# 51. MVP Work Packages

# JAA-MVP-01 — Security & Configuration

### Priority

**P0**

### Tasks

- [x] Rotate exposed credentials
- [ ] Remove credentials from repository
- [ ] Environment-variable configuration
- [ ] Production secrets configuration
- [ ] Verify `.gitignore`
- [ ] Search Git history for credentials
- [ ] Validate production environment
- [ ] Remove personal hard-coded configuration

### Acceptance

No production credential exists in source-controlled files.

---

# JAA-MVP-02 — Multi-User Profile Model

### Priority

**P0**

### Tasks

- [ ] Create user model
- [ ] Create career profile
- [ ] Create search preferences
- [ ] Create notification preferences
- [ ] Create Telegram connection
- [ ] Migrate single-user configuration
- [ ] Add profile CRUD
- [ ] Add validation

### Acceptance

Two users can have completely different search preferences without modifying server configuration.

---

# JAA-MVP-03 — Personalized Search Strategy

### Priority

**P0**

### Tasks

- [ ] Create `SearchStrategy`
- [ ] Generate role keywords
- [ ] Generate technology keywords
- [ ] Apply location preferences
- [ ] Apply remote preferences
- [ ] Apply source preferences
- [ ] Apply excluded keywords
- [ ] Support query expansion
- [ ] Add search strategy tests

### Acceptance

Two users searching at the same time can receive different search queries and results.

---

# JAA-MVP-04 — Search Run Engine

### Priority

**P0**

### Tasks

- [ ] Create `SearchRun`
- [ ] Create `PersonalizedSearchService`
- [ ] Move orchestration out of `main.py`
- [ ] Connect aggregator
- [ ] Connect deduplication
- [ ] Connect scorer
- [ ] Connect ranking
- [ ] Connect persistence
- [ ] Add failure states
- [ ] Add search metrics

### Acceptance

A complete personalized search can be executed through:

```python
await search_service.run_for_user(user_id)
```

---

# JAA-MVP-05 — Personalized Ranking

### Priority

**P0**

### Tasks

- [ ] Refactor scorer
- [ ] Role fit
- [ ] Skill fit
- [ ] Experience fit
- [ ] Location fit
- [ ] Technology fit
- [ ] Salary fit
- [ ] Company preference
- [ ] Freshness
- [ ] Novelty
- [ ] Match explanation
- [ ] Skill-gap extraction

### Acceptance

Every recommended job has:

```text
score
why_match
skill_matches
skill_gaps
ranking_reason
```

---

# JAA-MVP-06 — Job History / Novelty

### Priority

**P0**

### Tasks

- [ ] Track first seen
- [ ] Track last seen
- [ ] Track notification history
- [ ] Track opened
- [ ] Track saved
- [ ] Track ignored
- [ ] Track applied
- [ ] User-job relationship
- [ ] Prevent duplicate notifications

### Acceptance

The same job is not repeatedly sent to the user as a new opportunity.

---

# JAA-MVP-07 — Scheduling Engine

### Priority

**P0**

### Tasks

- [ ] Scheduler abstraction
- [ ] Daily frequency
- [ ] Every-two-day frequency
- [ ] User timezone
- [ ] `next_run_at`
- [ ] `last_run_at`
- [ ] Enable/disable
- [ ] Missed-run handling
- [ ] Scheduler health monitoring

### Acceptance

A user can configure:

```text
Every day
09:00
Asia/Dhaka
```

and the system automatically executes their personalized search.

A second user can configure:

```text
Every 2 days
18:00
Europe/London
```

and both schedules operate independently.

---

# JAA-MVP-08 — Personalized Telegram

### Priority

**P0**

### Tasks

- [ ] User Telegram connection
- [ ] Connection verification
- [ ] User-specific chat ID
- [ ] Personalized digest
- [ ] Match explanation
- [ ] Job buttons
- [ ] Save
- [ ] Ignore
- [ ] Prepare application
- [ ] Notification preferences
- [ ] Failure handling

### Acceptance

User A never receives User B's jobs.

---

# JAA-MVP-09 — Dashboard Integration

### Priority

**P1**

### Tasks

- [ ] Next search time
- [ ] Last search
- [ ] Search status
- [ ] Recommended jobs
- [ ] Match explanations
- [ ] Search history
- [ ] Save / ignore
- [ ] Application state
- [ ] Search settings
- [ ] Telegram settings

### Acceptance

The dashboard represents the same state delivered through Telegram.

---

# JAA-MVP-10 — Application Workspace

### Priority

**P1**

### Tasks

- [ ] Resume generation
- [ ] Cover letter generation
- [ ] Preview
- [ ] Download
- [ ] Application data
- [ ] Open job
- [ ] Copy fields
- [ ] Mark applied
- [ ] Application status

### Acceptance

A user can go from:

```text
Recommended Job
```

to:

```text
Application Ready
```

without leaving the product until the final submission step.

---

# JAA-MVP-11 — Observability

### Priority

**P1**

### Tasks

- [ ] Search logs
- [ ] Search run metrics
- [ ] Source metrics
- [ ] Notification metrics
- [ ] Error tracking
- [ ] Scheduler health
- [ ] Search duration
- [ ] Failure rate

### Acceptance

Any failed search can be diagnosed from logs.

---

# JAA-MVP-12 — Real User Testing

### Priority

**P0**

Start with:

```text
3–10 users
```

Do not immediately open the system to hundreds of users.

Each tester should configure:

```text
Profile
Target roles
Location
Salary
Schedule
Telegram
```

Then run the system for:

```text
7–14 days
```

---

# 52. Real User Testing Protocol

For every tester collect:

```text
Searches executed
Jobs discovered
Jobs recommended
Jobs opened
Jobs saved
Jobs ignored
Applications started
Applications submitted
Interviews
```

Ask users:

### Question 1

> How many recommended jobs were actually relevant?

### Question 2

> Did the search results match your career goals?

### Question 3

> Were there too many notifications?

### Question 4

> Were important jobs missing?

### Question 5

> Was the match explanation useful?

### Question 6

> Did the resume/cover-letter preparation save time?

---

# 53. MVP Success Criteria

The MVP is considered successful when:

## Reliability

```text
>95% scheduled searches complete successfully
```

## Relevance

```text
>70% of notified jobs are judged relevant
```

## Duplicate suppression

```text
<5% duplicate notifications
```

## Telegram delivery

```text
>98% successful notification delivery
```

## Search latency

Target:

```text
<2 minutes
```

for a complete normal search cycle.

---

# 54. User Experience Success

A new user should be able to:

```text
Create profile
        ↓
Set preferences
        ↓
Connect Telegram
        ↓
Choose daily/every-2-days
        ↓
Activate
```

in:

```text
<5 minutes
```

Then the agent should operate without requiring manual search execution.

---

# 55. Product Differentiation

The unique feature should NOT be:

> "We scrape jobs from many websites."

Many products can do that.

The differentiation should become:

> "Your personal AI career agent searches the internet periodically and learns which opportunities are actually relevant to you."

The product therefore has three layers:

```text
DISCOVERY
Find jobs.

INTELLIGENCE
Understand which jobs matter.

PERSONALIZATION
Learn what this specific person wants.
```

---

# 56. Future Intelligence Layer

After MVP validation, the architecture can evolve toward:

```text
User Profile
      ↓
Search Strategy
      ↓
Job Discovery
      ↓
LLM Job Understanding
      ↓
Personalized Ranking
      ↓
User Feedback
      ↓
Preference Model
      ↓
Adaptive Search Strategy
```

But this is **post-MVP**.

Do not build it prematurely.

---

# 57. Recommended Repository Evolution

Suggested structure:

```text
src/
│
├── alerts/
│   └── telegram.py
│
├── apply/
│   ├── auto_apply.py
│   ├── cover_letter.py
│   └── resume_generator.py
│
├── matching/
│   ├── scorer.py
│   ├── ranker.py
│   ├── deduplicator.py
│   ├── explanations.py
│   └── skill_gap.py
│
├── search/
│   ├── aggregator.py
│   ├── strategy.py
│   ├── service.py
│   ├── normalization.py
│   └── ...
│
├── scheduler/
│   ├── scheduler.py
│   ├── models.py
│   └── service.py
│
├── users/
│   ├── profile.py
│   ├── preferences.py
│   └── service.py
│
├── notifications/
│   ├── service.py
│   └── digest.py
│
├── tracker/
│   ├── database.py
│   ├── dashboard.py
│   └── ...
│
├── telemetry/
│   ├── events.py
│   └── metrics.py
│
└── main.py
```

Do not implement every directory immediately.

Introduce them as responsibilities are extracted.

---

# 58. Recommended Implementation Order

The implementation order is important.

## Phase 0 — Security

```text
Rotate secrets
↓
Environment configuration
↓
Verify deployment
```

---

## Phase 1 — Data Model

```text
User
↓
Profile
↓
Search Preferences
↓
Schedule
↓
Telegram
↓
User-Job relationship
↓
SearchRun
```

---

## Phase 2 — Personalized Search

```text
SearchStrategy
↓
Aggregator
↓
Deduplication
↓
History filtering
↓
Scoring
↓
Ranking
```

---

## Phase 3 — Scheduler

```text
Due users
↓
SearchService
↓
SearchRun
```

Support:

```text
daily
every_2_days
```

---

## Phase 4 — Telegram

```text
Search result
↓
Personalized digest
↓
User
```

Add interaction buttons.

---

## Phase 5 — Dashboard

Expose:

```text
Recommendations
Search status
Schedule
Preferences
Applications
```

---

## Phase 6 — Application Workspace

Connect:

```text
Job
↓
Resume
↓
Cover Letter
↓
Application
```

---

## Phase 7 — Real User Testing

Run:

```text
3–10 users
7–14 days
```

Measure everything.

---

# 59. Definition of Done

The MVP is **DONE** only when this scenario works.

### Scenario

A new user creates an account.

They enter:

```text
Target role:
AI Engineer

Skills:
Python
PyTorch
TensorFlow
Django
LLM

Location:
Bangladesh + Remote

Minimum match:
70%

Frequency:
Every 2 days

Time:
09:00

Timezone:
Asia/Dhaka
```

They connect Telegram.

Then:

```text
User does nothing.
```

Two days later:

```text
Scheduler
    ↓
Detects user is due
    ↓
Loads profile
    ↓
Builds personalized search
    ↓
Runs multiple sources
    ↓
Collects jobs
    ↓
Deduplicates
    ↓
Removes previously seen
    ↓
Scores
    ↓
Ranks
    ↓
Selects top 5
    ↓
Generates digest
    ↓
Sends Telegram
```

Telegram:

```text
Your Job Search

127 opportunities discovered.

5 strong new matches.

1. AI Engineer — Company A
   93% match

2. ML Engineer — Company B
   89% match

3. GenAI Engineer — Company C
   86% match

[View Jobs]
```

User clicks:

```text
View Jobs
```

They see:

```text
Why this matches you
Skill matches
Skill gaps
Salary
Location
Company
Job description
```

Then:

```text
Prepare Application
```

System generates:

```text
Tailored Resume
Tailored Cover Letter
```

User applies.

Then:

```text
Mark Applied
```

Application appears in:

```text
Applications
```

This is the complete MVP.

---

# 60. Final MVP Architecture

The target architecture is:

```text
                    ┌───────────────────┐
                    │       USER        │
                    └─────────┬─────────┘
                              │
                    Profile / Preferences
                              │
                              ▼
                    ┌───────────────────┐
                    │ SEARCH SCHEDULER  │
                    └─────────┬─────────┘
                              │
                         User is due
                              │
                              ▼
                    ┌───────────────────┐
                    │ SEARCH SERVICE    │
                    └─────────┬─────────┘
                              │
                    Personalized Strategy
                              │
                              ▼
                    ┌───────────────────┐
                    │ JOB AGGREGATOR    │
                    └─────────┬─────────┘
                              │
               ┌──────────────┼──────────────┐
               ▼              ▼              ▼
          LinkedIn        YC / WAS       Wellfound
               │              │              │
               └──────────────┼──────────────┘
                              │
                              ▼
                    ┌───────────────────┐
                    │ NORMALIZATION      │
                    └─────────┬─────────┘
                              │
                              ▼
                    ┌───────────────────┐
                    │ DEDUPLICATION      │
                    └─────────┬─────────┘
                              │
                              ▼
                    ┌───────────────────┐
                    │ HISTORY FILTER     │
                    └─────────┬─────────┘
                              │
                              ▼
                    ┌───────────────────┐
                    │ PERSONAL SCORER    │
                    └─────────┬─────────┘
                              │
                              ▼
                    ┌───────────────────┐
                    │ RANKING ENGINE     │
                    └─────────┬─────────┘
                              │
                         Top 5–10
                              │
                 ┌────────────┴────────────┐
                 ▼                         ▼
        ┌──────────────────┐      ┌──────────────────┐
        │    TELEGRAM      │      │    DASHBOARD     │
        └────────┬─────────┘      └────────┬─────────┘
                 │                         │
                 └────────────┬────────────┘
                              ▼
                         USER FEEDBACK
                              │
                              ▼
                    ┌───────────────────┐
                    │ APPLICATION        │
                    │ WORKSPACE          │
                    └─────────┬─────────┘
                              │
                              ▼
                    ┌───────────────────┐
                    │ APPLICATION TRACKER│
                    └───────────────────┘
```

---

# 61. The Most Important Architectural Principle

Do not think of this as:

```text
Job Scraper + Dashboard
```

anymore.

The MVP should be treated as:

```text
PERSONAL CAREER AGENT
```

with:

```text
Discovery
+
Personalization
+
Recommendation
+
Notification
+
Application Preparation
+
Tracking
```

The scheduled personalized search is the **agent loop**.

---

# 62. Immediate Next Sprint

The next engineering sprint should contain only these tasks:

### Sprint 1

```text
[ P0 ] Rotate exposed credentials
[ P0 ] Environment-based secrets
[ P0 ] User/profile data model
[ P0 ] Search preferences model
[ P0 ] Search schedule model
[ P0 ] User-job relationship
[ P0 ] SearchRun model
[ P0 ] PersonalizedSearchService
[ P0 ] SearchStrategy
[ P0 ] Personalized ranking
[ P0 ] Previous-job suppression
[ P0 ] Daily scheduler
[ P0 ] Every-2-days scheduler
[ P0 ] User timezone handling
[ P0 ] Personalized Telegram digest
```

### Sprint 2

```text
[ P0 ] Search Now
[ P1 ] Dashboard search settings
[ P1 ] Job intelligence page
[ P1 ] Match explanation
[ P1 ] Skill-gap display
[ P1 ] Save / Ignore
[ P1 ] Application workspace
[ P1 ] Application status
[ P1 ] Search analytics
[ P1 ] Scheduler monitoring
```

### Sprint 3

```text
[ P0 ] 3–10 real users
[ P0 ] 7–14 day test
[ P0 ] Collect feedback
[ P0 ] Measure relevance
[ P0 ] Measure notification quality
[ P0 ] Fix false positives
[ P0 ] Fix false negatives
[ P0 ] Improve ranking
[ P0 ] Improve onboarding
```

---

# 63. MVP Release Gate

Before tagging:

```text
v0.2.0
```

verify:

```text
[ ] No secrets in repository
[ ] Multiple users supported
[ ] Individual profiles supported
[ ] Individual Telegram connections supported
[ ] Daily schedule works
[ ] Every-2-day schedule works
[ ] Timezones work
[ ] Search runs are persisted
[ ] Duplicate jobs suppressed
[ ] Previously seen jobs suppressed
[ ] Personalized scores generated
[ ] Match explanations generated
[ ] Telegram digest works
[ ] Dashboard reflects search state
[ ] Resume generation works
[ ] Cover letter generation works
[ ] Application tracking works
[ ] Search failures are observable
[ ] Source failures don't kill entire search
[ ] Real-user test completed
```

---

# 64. Release Definition

## Job Apply Agent v0.2.0

### Theme

**Personalized Job Discovery**

### Core capability

> Automatically search for jobs for each user according to their own career profile and schedule, intelligently rank new opportunities, notify them through their personalized Telegram channel, and assist them through application preparation and tracking.

### Primary product loop

```text
PERSONAL PROFILE
      ↓
PERSONAL SEARCH
      ↓
SCHEDULED DISCOVERY
      ↓
PERSONAL RANKING
      ↓
PERSONAL NOTIFICATION
      ↓
USER FEEDBACK
      ↓
APPLICATION
      ↓
TRACKING
```

This loop is the actual MVP.

---

# 65. Post-MVP Direction

Only after real-user validation should the system evolve toward:

```text
Adaptive Search
       ↓
LLM Job Understanding
       ↓
Behavioral Preference Learning
       ↓
Career Trajectory Modeling
       ↓
Application Strategy
       ↓
Interview Preparation
       ↓
Follow-up Automation
       ↓
Career Intelligence
```

Eventually:

> Job Apply Agent should stop being a job-search automation tool and become a continuous AI career operating system for an individual.

But **v0.2 should prove the first loop before building the larger vision.**
