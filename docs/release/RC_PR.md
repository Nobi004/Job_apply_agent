# RC PR body (paste-ready) — develop → main — VERDICT: NO-GO, DO NOT MERGE

> **Status: NO-GO. This PR must NOT be merged.**
> Paste this body when a human with repo access opens the RC PR.
> No PR was opened or merged by automation (no `gh pr create`, no merge —
> remote `gh` API returns 404 from this environment; see `BRANCH_PROTECTION.md`).

## 1. Scope statement (corrected against evidence — read this first)

The plan premise for this task was "branch is hardening-only, zero features".
**The evidence contradicts that premise**, so this bundle states the truth:

- `git diff develop...HEAD --stat` = **41 files, +3875/−16**, and the
  non-`docs/release` file list includes real feature work:
  `src/api/routes/resumes.py` (+379), `src/resume/*`, `src/models/resume.py`,
  `src/api/routes/applications.py`, `src/api/routes/ats.py`,
  `frontend/src/app/(dashboard)/resumes/*`, `frontend/src/lib/api.ts`,
  `alembic/versions/5c5673f26731_resume_library.py`,
  `alembic/versions/59bda3d505e9_application_source_resume.py`,
  `tests/test_resumes.py` (+485), `requirements.txt` (pypdf 4.3.1 → 6.18.1).
- Reason: `chore/production-release-gates` was cut from the
  `feature/resume-library` lineage, not from pure `develop`. The 14 commits
  `490ddf9..4f7e8f0` (resume library: migration, parser, upload pipeline,
  ATS, recommender, frontend, storage-lifecycle fixes) are **features**
  that `develop` (merge-base `c9b3f49`) does not contain.
- The 11 commits `03ffe5c..8994c28` on top are genuine release hardening
  (PG-16 CI gate, branch-protection doc, E2E transcripts, scheduler probe,
  persistence matrix, backup/restore scripts, config fail-fast, storage +
  observability proof, staging ledger).

**Consequence — required sequencing (binding):**

1. **First:** `chore/production-release-gates` → `develop` (after rebase onto
   current `develop`; this carries resume-library features + hardening into
   `develop` together — it is a feature-bearing merge, review it as such).
2. **Then, only after that merge + green CI on `develop`:** `develop` → `main`
   (the true RC). This PR body describes step 2, and step 2 is **NO-GO**
   until the P0 items in §5 close.

## 2. Commit list (`git log HEAD --not develop`, merge-base `c9b3f49`)

Merge-base vs `develop`: `c9b3f49` ("fix(auth): pin cryptography for RS256
Google ID-token verify + oauth tests"). 25 commits on the branch:

```text
8994c28 docs(release): observability proof and staging ledger
0b560d4 docs(release): storage verification for Compose and Render
9619a7e fix(config): fail-fast OpenRouter key and explicit Ollama endpoint in production
8cb28b2 feat(release): backup and restore scripts with destructive proof
4a5f42f docs(release): persistence matrix across restart and recreate
58bf2c1 test+fix(scheduler): restart/idempotency/concurrency probe with evidence
e5a9a6f test(release): PG lifecycle E2E plus staging manual script
22b63d5 docs(release): clarify bot/scheduler healthcheck status in E2E transcript
3f051f7 docs(release): clean Compose E2E transcript with restart proof
4a09be7 docs(release): branch protection policy and enforcement proof
03ffe5c ci: add required PostgreSQL 16 parity gate (migrate + smoke)
4f7e8f0 test(resume): assert no-orphan cleanup in commit-after-promote test
a60f417 test(resume): cover commit-after-promote and delete-missing-file cases
cd5c1a9 fix(resume): atomic upload flush-promote-commit with compensating cleanup
1d71013 fix(resume): bounded upload read, failure-safe storage lifecycle, explicit import schema
356bf69 fix(resume): advance single-head gate to 59bda3d505e9 after resume migrations
57e9595 fix(resume): bump pypdf 4.3.1 to 6.18.1, clears 77 pip-audit findings
3d0cf52 feat(resume): library frontend, workspace picker, nav, changelog
b1b6b58 feat(resume): per-application attach and recommender
662b801 feat(resume): ATS check for any resume-job pair
2dfd03b feat(resume): confirm-import merge
da8ee31 feat(resume): upload pipeline endpoints
27585ae feat(resume): text extraction and dual-engine parser
1450f2c style(resume): ruff fixes on model and tests
490ddf9 feat(resume): library tables migration
```

Release-gates evidence docs added on the branch (`docs/release/`):
`BACKUP_RESTORE.md`, `BRANCH_PROTECTION.md`, `COMPOSE_E2E_TRANSCRIPT.md`,
`OBSERVABILITY.md`, `PERSISTENCE_MATRIX.md`, `SCHEDULER_PROBE.md`,
`STAGING.md`, `STAGING_E2E_SCRIPT.md`, `STAGING_LEDGER.md`, `STORAGE.md`
(+ this file `RC_PR.md`).

## 3. Gate table (from `STAGING_LEDGER.md`, Task 14 — verdict NOT READY)

| Gate | Verdict | Evidence pointer |
|---|---|---|
| REL-001 storage atomicity | PASS | `cd5c1a9` flush-promote-commit; `a60f417`, `4f7e8f0` edge tests; `tests/test_resumes.py` green |
| REL-002 PR #5 CI + merge doc | NOT TESTED | Resume content in branch but **no CI run URLs recorded**; remote CI unreachable (`gh` → 404) |
| REL-003 hardening branch | PASS | `git branch --show-current` → `chore/production-release-gates`; HEAD `8994c28` |
| REL-004 PG-16 CI | PARTIAL | `03ffe5c` adds `Integration (PostgreSQL 16)` job; `tests/test_release_lifecycle.py` (`e5a9a6f`) — remote run NOT TESTED |
| REL-005 branch protection | NOT TESTED | `BRANCH_PROTECTION.md`: ruleset read → 404, protection NOT confirmed; UI recipe + check names pinned |
| REL-006 clean Compose E2E | PASS | `COMPOSE_E2E_TRANSCRIPT.md` (down -v → build → ps/logs/`alembic current`/health + restart proof; bot/scheduler `unhealthy` = known non-gating artifact) |
| REL-007 lifecycle E2E | PARTIAL | `tests/test_release_lifecycle.py` (automated) + `STAGING_E2E_SCRIPT.md` (manual, order-binding) — full manual transcript NOT recorded |
| REL-008 scheduler | PARTIAL | `SCHEDULER_PROBE.md` + `tests/test_scheduler_concurrency.py` (9 passed); in-process overlap guard (`src/worker/scheduler.py:35`) — multi-instance still duplicates, operate at exactly 1 replica |
| REL-009 persistence | PASS | `PERSISTENCE_MATRIX.md` — PG + files + events survive `restart` and recreate-keeps-volumes |
| REL-010 backup/restore | PASS | `scripts/backup.sh`, `scripts/restore.sh`, `BACKUP_RESTORE.md` — destroy→fresh→restore→verify green |
| REL-011 prod config (OpenRouter) | PARTIAL | `9619a7e` fail-fast key + explicit Ollama endpoint; `tests/test_llm_config_failfast.py` — redacted Render boot proof NOT TESTED |
| REL-012 prod storage both targets | PARTIAL | `STORAGE.md`: **Compose GO**; **Render NO-GO** (no `disk:` in `render.yaml`, ephemeral FS) — release blocker for file features |
| REL-013 observability | PARTIAL | `OBSERVABILITY.md`: auth/health-degradation/LLM-fail PROVEN live; 5xx/unhandled/scheduler-exc/doc-gen/DB-degraded code-verified; Sentry ABSENT, JSON logs off, no alerts (3 P1 GAPs) |
| REL-014 staging ledger | PASS | `STAGING_LEDGER.md` + `STAGING.md` — all 16 gates dispositioned, zero unexplained NOT TESTED |
| REL-015 RC PR | NOT TESTED | This file IS the deliverable; PR not opened (correctly — blocked on this ledger) |
| REL-016 tag/deploy/smoke | NOT TESTED | No tag, no deploy, no smoke; `docs/release/ROLLBACK.md` **not yet written** (Task 16 pre-merge work) |

## 4. P1 disposition (accepted with mitigation — do NOT block merge once P0 closes)

| Item | Disposition | Mitigation / follow-up + owner |
|---|---|---|
| REL-008 scheduler multi-instance duplication | Accepted (P1) | Operate scheduler at **exactly 1 replica**; follow-up issue text in `SCHEDULER_PROBE.md` (PG advisory lock / `SELECT … FOR UPDATE SKIP LOCKED` / `UNIQUE(user_id, scheduled_for)`) — owner: backend |
| REL-013 GAP-1: no live 5xx/unhandled/scheduler-exc/doc-gen sample; Sentry absent | Accepted (P1) | Manual-log runbook (`OBSERVABILITY.md` §9); set `SENTRY_DSN`, capture first real 5xx — owner: backend |
| REL-013 GAP-2: staging logs human-readable, not JSON (`LOG_JSON` unset) | Accepted (P1) | Set `LOG_JSON=true` (+ `LOG_FILE` if wanted) for prod/staging — owner: backend/ops |
| REL-013 GAP-3: no metric export, no alerts | Accepted (P1) | Minimal Sentry/log-based alert post-GAP-1; manual watch until then — owner: ops |
| bot/scheduler `unhealthy` Compose status | Accepted (non-gating) | Healthcheck probes a port the process doesn't serve; ticks succeed; documented in `COMPOSE_E2E_TRANSCRIPT.md`, `STAGING_E2E_SCRIPT.md`, `STAGING.md` |

## 5. Required human actions checklist (P0 — ALL must close for GO)

- [ ] **Remote CI green at SHAs:** confirm green runs for the hardening-branch
      HEAD and for `develop` after the step-1 merge (gates REL-002/004:
      `Backend`, `Frontend`, `Docker`, `Integration (SQLite + API)`,
      `Integration (PostgreSQL 16)`); attach run URLs to the PR.
      Owner: release captain. (`gh` API → 404 from automation; human only.)
- [ ] **Branch protection enforced:** apply rulesets on `develop` + `main`
      per `BRANCH_PROTECTION.md` UI recipe (require PR, the 5 checks above,
      block force pushes/deletion), then record enforcement proof
      (REL-005). Owner: repo admin.
- [ ] **Render disk decision (REL-012, release blocker for file features):**
      attach a persistent disk (e.g. `/app/data`, ≥ 1 GB) with `DATA_ROOT`
      under it, OR scope the Render release to non-file features with an
      explicit ephemeral-uploads warning, OR defer Render file support.
      Owner: tech lead.
- [ ] **Render Redis decision (REL-011/014 parity):** no Redis in
      `render.yaml` — add Redis or accept in-memory fallback (degraded rate
      limiting). Owner: tech lead.
- [ ] **Render LLM keys + boot proof (REL-011):** set `LLM_PROVIDER=openrouter`
      + `OPENROUTER_API_KEY` (`sync:false`) and record a redacted boot proof
      on Render. Owner: release captain at deploy smoke.
- [ ] **Staging manual transcript (REL-007):** execute `STAGING_E2E_SCRIPT.md`
      end-to-end (register → … → restart re-verify) against the Compose
      staging stack and attach the transcript (redact tokens/`eyJ`).
      Owner: release captain.
- [ ] **Rollback doc (REL-016):** write `docs/release/ROLLBACK.md` (Task 16
      pre-merge work) before any merge to `main`. Owner: release captain.
- [ ] **Step-1 merge first:** rebase `chore/production-release-gates` onto
      current `develop`, merge hardening → `develop` (feature-bearing —
      review resume-library code as features, not hardening), confirm CI
      green on `develop`. Only then open `develop` → `main`.

## 6. Verdict

**NO-GO for merge to `main`.** P0 items open: remote-CI confirmation
(REL-002/004), branch-protection enforcement (REL-005), Render disk NO-GO
for file features + Redis absence (REL-011/012/014), manual staging
transcript (REL-007), Render boot proof (REL-011), rollback doc (REL-016) —
plus the step-1 hardening → `develop` merge must happen first.

**What GO needs:** every P0 checkbox in §5 closed with linked evidence,
ledger re-verdict READY, then (and only then) human opens `develop` → `main`
and merges with explicit instruction. P1 items in §4 are accepted with
mitigation and do not block once P0 closes.

No secrets appear in this bundle. Nothing was merged; no PR was opened.
