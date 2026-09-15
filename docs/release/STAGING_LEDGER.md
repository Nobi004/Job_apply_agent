# Staging ledger — REL-014 (PASS / FAIL / NOT TESTED per gate)

Date: 2026-09-15 · Branch: `chore/production-release-gates` (HEAD moves with hardening commits — see `.superpowers/sdd/2026-09-14-production-release-gates/progress.md`)
Staging = live Compose stack (see `STAGING.md`). Vocabulary only:
PASS / FAIL / PARTIAL / NOT TESTED. Nothing is PASS without a cited artifact.
Every NOT TESTED has a one-line explanation + owner — zero unexplained.

| Gate | Verdict | Evidence pointer | Note / owner if not PASS |
|---|---|---|---|
| REL-001 storage atomicity | PASS | `cd5c1a9` flush-promote-commit fix; `a60f417`, `4f7e8f0` edge tests; `tests/test_resumes.py` green | — |
| REL-002 PR #5 CI + merge doc | NOT TESTED | resume-library content present in branch (`git diff develop...HEAD`, 22+ files, migrations `5c5673f26731`, head `59bda3d505e9`) but no CI run URLs recorded | Remote CI unreachable from here (`gh` ruleset API → 404, see `BRANCH_PROTECTION.md`); owner: release captain to attach PR + `develop` CI links |
| REL-003 hardening branch | PASS | `git branch --show-current` → `chore/production-release-gates`; HEAD `0b560d4`; diff is release-gates only | — |
| REL-004 PG-16 CI | PARTIAL | `03ffe5c` adds `Integration (PostgreSQL 16)` job (migrate + smoke); `tests/test_release_lifecycle.py` (`e5a9a6f`) | Job definition in-repo, remote run NOT TESTED (`gh` 404); owner: human to confirm green run before RC |
| REL-005 branch protection | NOT TESTED | `BRANCH_PROTECTION.md`: ruleset read → 404, protection NOT confirmed active, UI recipe + check names pinned | Owner: repo admin (human) to apply rulesets on `develop` + `main`; enforcement proof pending |
| REL-006 clean Compose E2E | PASS | `COMPOSE_E2E_TRANSCRIPT.md` (down -v → build → ps/logs/`alembic current`/health + restart proof) | bot/scheduler `unhealthy` = known non-gating healthcheck artifact, documented |
| REL-007 lifecycle E2E | PARTIAL | `tests/test_release_lifecycle.py` (automated) + `STAGING_E2E_SCRIPT.md` (manual, order-binding) | Full manual staging run transcript not recorded; owner: release captain to execute script and attach transcript |
| REL-008 scheduler | PARTIAL | `SCHEDULER_PROBE.md` + `tests/test_scheduler_concurrency.py` (9 passed); in-process overlap guard (`src/worker/scheduler.py:35`) | Multi-instance (`--scale scheduler=2`) still duplicates — LIMITATION, operate at exactly 1 replica; follow-up issue text in probe doc; owner: backend |
| REL-009 persistence | PASS | `PERSISTENCE_MATRIX.md` — PG + files + events survive `restart` and recreate-keeps-volumes (ids/hashes cited) | — |
| REL-010 backup/restore | PASS | `scripts/backup.sh`, `scripts/restore.sh`, `BACKUP_RESTORE.md` — destroy→fresh→restore→verify green | — |
| REL-011 prod config (OpenRouter) | PARTIAL | `9619a7e` fail-fast OpenRouter key + explicit Ollama endpoint; `tests/test_llm_config_failfast.py` | Redacted boot proof on Render NOT TESTED (can't boot Render from here); owner: release captain at deploy smoke |
| REL-012 prod storage both targets | PARTIAL | `STORAGE.md`: Compose GO (mount/rw/perms/backup proven); **Render NO-GO** (no `disk:` in `render.yaml`, ephemeral FS) | Release blocker for resume/doc features on Render — team decision pending; owner: tech lead (attach disk or scope Render to non-file features) |
| REL-013 observability | PARTIAL | `OBSERVABILITY.md`: 8 classes — auth/health-degradation/LLM-fail PROVEN live; 5xx/unhandled/scheduler-exc/doc-gen/DB-degraded code-verified; Sentry ABSENT, JSON logs off, no alerts (3 P1 GAPs) | GAP-1..3 owners: backend/ops; manual-log runbook in doc until Sentry set |
| REL-014 staging ledger | PASS | this file + `STAGING.md` — all 16 gates dispositioned, zero unexplained NOT TESTED | — |
| REL-015 RC PR | NOT TESTED | PR `develop → main` not opened (correctly — blocked on this ledger's review) | Owner: release captain after P0 disposition |
| REL-016 tag/deploy/smoke | NOT TESTED | No tag, no deploy, no smoke; `docs/release/ROLLBACK.md` not yet written (Task 16 pre-merge work) | Owner: release captain; rollback doc must exist before merge |

## Release decision input (from this ledger)

- **NOT READY for RC.** Open P0 items: remote-CI confirmation (REL-002/004),
  branch protection enforcement (REL-005), Render decisions — Redis absence
  (REL-011/014 parity), disk NO-GO for file features (REL-012) — plus manual
  staging run transcript (REL-007) and Render boot proof (REL-011).
- **CONDITIONAL items (P1, accepted with mitigation):** scheduler 1-replica
  operation (REL-008), observability GAP-1..3 with manual runbook (REL-013).
- **NO-GO triggers if ignored:** any unexplained NOT TESTED (none — all
  explained above), restore unproven (proven), secret/PII in logs (scanned
  clean — no values printed in any probe; tokens kept outside repo).
