# TechArenaX Season 01 — CareerOS competition audit and improvement plan

**Target theme:** Theme 01 — Empower People  
**Target category:** Career & Work Productivity  
**Repository:** https://github.com/Nobi004/Job_apply_agent  
**Competition branch:** `feat/techarenax-careeros-improvements`  
**Base branch:** `codex/azure-free-demo`  
**Audit basis:** repository source, deployment documentation, free-runtime route composition, frontend pages, and regression tests inspected on 2026-12-09.

## 1. Executive decision

CareerOS is a credible fit for the Career & Work Productivity category. It already helps a job seeker discover relevant opportunities, assess resume/job-description alignment, identify skill gaps, prepare for interviews, maintain professional contacts, and track applications.

The competition improvement should not be another generic job board or a cosmetic dashboard refresh. The strongest product story is:

> CareerOS turns a job seeker's current experience into an explainable path toward better employment opportunities: understand your strengths, see why a role fits, identify the next skills to build, and track progress from discovery to outcome.

**Recommended competition differentiator:** an evidence-grounded Career Growth Plan connected to real job requirements and the user's own profile, skills, resume analysis, and application activity.

## 2. Repository and deployment baseline

### Branch/deployment safety

- The repository default branch is `main`.
- The production Azure deployment is built from `codex/azure-free-demo`, not arbitrary feature branches.
- The repository comparison reported `main` and `codex/azure-free-demo` as diverged (main: 5 commits not in the deployment branch; deployment branch: 9 commits not in main at audit time).
- A dedicated branch, `feat/techarenax-careeros-improvements`, was created from the current `codex/azure-free-demo` head (`e71efeed26de651c4866da463a9411bb0edbd5a4`).
- The Azure deployment workflow only deploys pushes/manual releases on `codex/azure-free-demo`; pushes to the competition branch do not deploy production. Do not merge this work into the deployment branch until explicitly reviewed and release-ready.

### Technology and live runtime

- Frontend: Next.js 14, React 18, TypeScript, Tailwind CSS.
- Backend: Python 3.11, FastAPI, SQLAlchemy, Pydantic.
- Current free Azure runtime: SQLite and persistent local resume storage.
- Job data in the free runtime: Remotive public remote-job feed, cached for up to six hours; the feed itself may be delayed by 24 hours.
- AI providers, paid document generation, billing, continuous workers/scheduled search, email delivery, and automatic employer application submission are not enabled in the free deployment.
- User-facing analysis currently available in free mode is local/heuristic; interview preparation and outreach are template-based.
- CareerOS application tracking is a user-maintained progress record. It does not submit a job application to an employer.

The competition demo must use the enabled free runtime or clearly label any isolated prototype. Do not present source-only modules as live features.

## 3. Existing capability inventory

| Capability | Repository evidence | Competition value |
|---|---|---|
| Google sign-in and personal workspace | `src/api/free_demo.py`, auth routes, frontend auth pages | Personal, isolated experience |
| Career profile, skills, experience, preferences | `src/api/routes/profile.py`, Profile page | Career context and candidate baseline |
| On-demand job discovery | `src/api/free_features.py`, Jobs and Search pages | Real opportunity discovery |
| Save/ignore and job details | jobs/search routes and pages | User-controlled opportunity shortlist |
| Resume library and parsing | resume routes, Resume page | Candidate evidence |
| Local ATS scan and skill-gap analysis | `src/api/routes/ats.py`, ATS/skill-gap analyzers | Identify job-specific gaps |
| Manual application lifecycle | applications/tracking routes and pages | Progress and outcomes |
| Career analytics | `/career/analytics`, tracking endpoints, Analytics page | Outcome visibility |
| Contacts and follow-up records | networking routes and Outreach page | Professional networking |
| Interview preparation and outreach drafts | networking services and Outreach page | Preparation support |
| Telegram connection/digest | free feature routes and Telegram page | Optional notifications |
| AI connector/OAuth and MCP integration | integration routes and connector tests on deployment branch | Extensible assistant access; not the core competition differentiator |

### Important implementation observation

The free-mode `/career/strategy` endpoint currently returns generic fixed insight/action strings and empty breakdown/trend collections around the analytics overview. The dashboard component labels this section **“AI Insights”** and **“Best Time to Apply”**, while the response explicitly says statistically reliable timing recommendations are unavailable. This is a trust and product-quality gap: the competition edition should replace unsupported AI-sounding claims with transparent, evidence-based career guidance.

## 4. Gap analysis

### High-priority product gaps

1. **No end-to-end learning plan:** skill-gap analysis returns matched/missing skills and suggestions, but the inspected free workflow does not provide a persisted, user-progress-tracked learning roadmap.
2. **Weak explainability:** job cards show a match score, but the product should make the evidence behind the score understandable (matched skills, missing requirements, location/work-mode constraints, and source freshness).
3. **Generic strategy content:** current strategy content is largely fixed rather than derived from the user's own gaps and goals.
4. **Unclear score semantics:** the free-mode match score is a local skill-overlap heuristic, not an employer probability, ATS guarantee, or AI prediction. The UI should explain this plainly.
5. **Demo narrative is fragmented:** profile, resume analysis, jobs, learning actions, and application tracking exist as separate screens. The competition demo should connect them into one clear user journey.
6. **Empty-state and sample-data risk:** the demo should guide a new user through a fictional sample workflow without implying fictional activity is a real employment outcome.

### Historical issues to re-verify before changing

The October 11, 2026 manual audit recorded potentially misleading job-score component displays, inconsistent saved-state indicators, search timestamp refresh behavior, generic outreach wording, and some unavailable controls. These are historical findings, not proof that each defect still exists on the current competition branch. Reproduce them before modifying code.

## 5. Recommended competition scope

### P0 — trust, clarity, and demo readiness

- Make all feature availability explicit: enabled, unavailable in free mode, or planned.
- Replace the generic “AI Insights” label/content with transparent, data-backed Career Guidance.
- Explain match-score calculation and show the actual evidence available to support it.
- Fix or remove misleading score components and stale save-state actions after reproducing current behavior.
- Ensure empty states guide a first-time user through the next useful action.
- Keep all personal records user-scoped and preserve the public demo account's read-only policy.

### P1 — signature feature: Career Growth Plan

Build a practical, persistent learning plan from existing candidate and opportunity data:

1. Select a target role or a saved job.
2. Extract required skills from its job description using the existing local skill-gap analyzer.
3. Compare requirements with the user's profile skills and selected resume text.
4. Group missing/partial skills into prioritized learning actions. Explain why each skill matters using the job requirement as evidence.
5. Let the user set a target date, mark an action as planned/in progress/completed, and add a proof-of-learning note or project link.
6. Recalculate progress from completed actions; do not claim that completion alone proves proficiency or guarantees employability.
7. Keep the plan persistent per user in the existing SQLite database.

The first release should be deterministic/local-first and incur no paid API or hosting costs. Avoid invented course links, fabricated labor-market demand, or unsupported proficiency scores. Curated learning-resource links can be added only after source validation.

### P2 — explainable opportunity workflow

- Add a “Why this matches” explanation to a job detail view.
- Show matched and missing skills from the available profile/description evidence.
- Explain that the displayed match is a heuristic.
- Show original listing source and freshness limitations.
- Connect “Save job” to “Build a growth plan” and “Track application” without implying CareerOS submits the application.

### P3 — competition presentation

- Create a concise, responsive walkthrough using a clearly fictional candidate profile.
- Prepare a short demo script that demonstrates a real workflow, not just static screenshots.
- Update README/competition documentation with accurate live-vs-planned feature boundaries.
- Produce submission description, architecture diagram, and demo video only after the implementation is verified.

## 6. Suggested end-to-end demo

1. Sign in with a competition test account.
2. Review a candidate profile and skills.
3. Upload a fictional text-based resume and inspect extracted details.
4. Run local resume analysis and inspect its limitations.
5. Search the available public job feed and open a relevant role.
6. Inspect the explainable match: matched skills, missing skills, and source limitations.
7. Create a Career Growth Plan from the selected role.
8. Mark one learning action in progress and another completed; show persisted progress after refresh.
9. Save the job and create a manual application-tracking record.
10. Show the analytics view and explain that metrics represent user-entered tracking activity.

No real person's resume, email, phone number, application, or employer communication should be used in the public demo.

## 7. Evaluation mapping

| TechArenaX judging criterion | Evidence the demo should show |
|---|---|
| Problem Solving & Relevance (25%) | A job seeker sees a concrete gap between current skills and a real role |
| Functionality & Completeness (25%) | Profile → role → explainable gap → learning plan → tracked progress |
| UI/UX & Accessibility (20%) | Clear navigation, mobile layout, keyboard/focus behavior, accessible labels, helpful empty/error states |
| Innovation & Creativity (20%) | Explainable career guidance connected to a persistent, evidence-based learning plan |
| Code Quality & Maintainability (10%) | Typed API contracts, user-scoped persistence, deterministic logic, tests, clear free-runtime boundaries |

## 8. Technical implementation plan

1. Add a dedicated learning-plan domain model/table with user ownership, target role/job reference, source evidence, skill/action records, status, timestamps, and optional proof note/link.
2. Register the model with the existing SQLAlchemy model initialization so the free SQLite runtime creates the new table safely. Confirm startup behavior and existing-data compatibility before deployment.
3. Add authenticated, verified-user endpoints to create/read/update a plan and update action status. Validate ownership on every operation.
4. Reuse the existing skill-gap analyzer; keep score/priority semantics explicit and deterministic.
5. Add a Career Growth page and entry points from job details and resume/skill-gap analysis.
6. Add backend tests for persistence, user isolation, invalid transitions, missing jobs/resumes, and no paid-provider invocation.
7. Add frontend type checks/build and manual responsive/accessibility checks.
8. Verify production release markers and health only after an explicitly approved deployment. Do not deploy from the feature branch.

## 9. Acceptance criteria

- A user can create a learning plan from a saved job or pasted job description.
- The plan identifies matched and missing skills with traceable source text/evidence.
- A user can update action status and see progress persist after reload.
- One user's plans/actions cannot be read or modified by another user.
- The public shared demo account remains read-only.
- No paid LLM, paid storage, paid hosting, or new billing dependency is introduced.
- Existing profile, search, resume, job, application, analytics, and Telegram workflows remain regression-tested.
- UI copy never implies automatic job submission, actual AI reasoning, verified labor-market demand, or guaranteed hiring outcomes where those are not present.
- The competition demo can be completed using a clearly fictional test profile and a repeatable script.

## 10. Scope control and non-goals

- Do not rebuild CareerOS as a separate application.
- Do not rewrite authentication, deployment, or the existing job-search pipeline unless a reproduced blocker requires it.
- Do not enable billing, paid AI providers, paid scrapers, external storage, or scheduled workers.
- Do not implement automatic job applications or automated recruiter messaging.
- Do not claim the product guarantees ATS passage, interviews, or employment.
- Do not merge to `main` or `codex/azure-free-demo` without review.

## 11. Verification status and limits

This is a targeted repository-grounded architecture and feature audit, not a claim that every source file, every one of the 132 Python test files, every UI state, or the current live Azure deployment was exhaustively re-executed during this pass. The branch, workflow, runtime composition, key feature modules/pages, deployment docs, and relevant regression tests were inspected. The live release-marker URLs were not independently retrievable through the available browser fetch, so the currently deployed revision still needs a direct verification before any release decision.

**Next engineering step:** implement P0 trust/clarity fixes and the P1 Career Growth Plan on this feature branch, starting with backend schema/API and tests before frontend integration.
