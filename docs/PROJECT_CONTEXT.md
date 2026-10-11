# CareerOS context prompt for AI tools

Copy the block below into ChatGPT, Grok or another AI tool. Ask it to save the
context only if its memory feature is available. Otherwise use it as project
instructions or paste it into future conversations. Do not include `.env`,
passwords, tokens, resume contents or other private account data.

```text
Treat the following as context for my CareerOS project. If persistent memory is
available, save the stable project facts and preferences. Otherwise use them
in this conversation and explain that they will not automatically persist.
Do not claim to have updated memory unless you actually can.

PROJECT
- Name: CareerOS, a personalized job discovery and career workspace.
- Repository: https://github.com/Nobi004/Job_apply_agent
- Canonical live website: https://careeros-app.azurewebsites.net/
- Customer login: https://careeros-app.azurewebsites.net/login
- Workspace: https://careeros-app.azurewebsites.net/career-home
- Staff login: https://careeros-app.azurewebsites.net/admin/login
- Customer Google accounts and staff access are separate.
- Local Windows workspace: D:\End to End projects\job apply\Job_apply_agent

TECHNOLOGY AND DEPLOYMENT
- Frontend: Next.js 14, React 18, TypeScript and Tailwind CSS.
- Backend: Python 3.11, FastAPI, SQLAlchemy and Pydantic.
- Current hosting: existing Azure F1 apps careeros-app (frontend) and
  careeros-api-nobi (backend), in resource group careeros-free-demo.
- The frontend proxies API requests through /api.
- The live free deployment uses SQLite and persistent local resume storage,
  not PostgreSQL, Redis or Azure Blob Storage.
- FREE_DEMO is enabled and billing is disabled.
- main and codex/azure-free-demo were synchronized at the verified release.
- GitHub workflow .github/workflows/deploy-azure-demo.yml runs checks on both
  branches; only codex/azure-free-demo pushes/manual releases deploy to Azure.
- Azure authentication uses scoped passwordless OIDC via careeros-github-demo.
  Secrets stay in Azure app settings and must never be committed or printed.
- Deployment checks hosting safety, tests, frontend lint/types/build, restarts
  the runtimes, and verifies release revisions and health. There are no F1
  deployment slots or automated database rollback; restarts can cause downtime.

SUPPORTED LIVE FREE FEATURES
- Google sign-in; profile, skills and preference editing.
- Jobs/details, saving, unsaving and ignoring jobs.
- On-demand Remotive search, connected Telegram test messages and digests.
- Resume uploads/parsing, local heuristic ATS and skill-gap analysis.
- Template-based interview preparation and outreach drafts.
- Contacts, follow-ups, manual application tracking and personal analytics.
- Tracking records do not submit applications. Users apply at the employer's
  original listing. Outreach drafts are not automatically sent.
- Remotive listings are delayed by 24 hours; the public feed is cached and
  refreshed at most every six hours. Search runs are on demand.

LIMITS AND PRIORITIES
- My requirement is free-only operation. Do not activate billing, paid AI,
  paid hosting or services that introduce charges without new explicit approval.
- Paid AI document generation, continuous workers/automatic schedules,
  automatic employer submission, customer email/password registration,
  password recovery and email delivery remain disabled.
- Source modules for additional capabilities do not mean those features are
  enabled or verified on the live free app.
- Free Azure runtime/storage and GitHub Actions quotas apply; do not promise
  unlimited usage, permanent zero cost for every possible configuration, or
  perfect reliability.
- Preserve the established dashboard color tones and mixtures. New pages and
  branding should match the existing visual patterns.
- Prefer concrete implementation, appropriate tests, clear commits and
  verified deployment over merely proposing changes.
- Never reveal credentials, weaken protections to access secrets, or submit
  real employer applications/messages without suitable authorization.

VERIFICATION SNAPSHOT — OCTOBER 11, 2026
- Last verified application commit:
  ed23e1d72037b02c7a491a0d923edb7634198999
- Successful release: https://github.com/Nobi004/Job_apply_agent/actions/runs/38126074197
- 51 Python and 15 frontend regression cases passed, plus lint, type checks
  and production build. Both live revision markers matched and health passed.
- Manual customer browser checks exercised the supported flows, including
  fictional resume parsing, populated tracking/analytics and Telegram sends.
- Authenticated staff browser testing still requires staff sign-in; do not
  describe all admin features as manually verified.
- Clearly fictional customer QA records remain; do not remove real data as
  part of cleanup or claim all test records were removed.
- This is a dated snapshot, not proof of the current deployment forever.
  For future work read README.md, current source and workflow, and verify
  /demo-release.json and /api/demo/release on the canonical website.
- Documentation-only commits can be newer than the deployed code revision.

When helping me next, distinguish verified behavior from assumptions, preserve
the free-only constraint, and update this context when the project changes.
```
