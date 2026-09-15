# REL-008 — Scheduler restart / idempotency / concurrency probe

Date: 2026-09-14 · Branch: `chore/production-release-gates`
Test file: `tests/test_scheduler_concurrency.py` (9 tests, all passing)
Source fix: `src/worker/scheduler.py` (in-process overlap guard only)

## Method note (live probing impossible — stated explicitly)

Live Docker probing was **not possible** in this environment: the Docker daemon
is unavailable (`docker compose ps` fails — cannot connect to the Docker API),
so Steps 1 (restart) and 3 (live `--scale scheduler=2`) could not be executed
against a running stack, and live PG could not be seeded/queried. Per the task
brief, the mechanism is instead proven **deterministically at code level** on a
throwaway SQLite DB using the same code path
(`PersonalizedSearchService.run_for_user` / `scheduler._tick`), with an offline
`_NoopAggregator` (zero jobs, no network). No live data was mutated. Nothing in
this report is live-measured; all counts below are from the deterministic probe
tests. The Docker stack was not touched (no `down -v`, no restarts).

## Step 1: Restart-safety probe — code-level analysis (no live counts)

`run_for_user()` (`src/search/service.py:40`) advances
`search_prefs.next_run_at` to a future time and the tick commits
(`src/worker/scheduler.py`, `session.commit()` after each user). Consequences:

- Restart **after a completed tick**: user is no longer due → no re-run. SAFE.
- Restart **mid-tick** (crash between `flush()` and `commit()`): the
  `SearchRun` row rolls back → restart retries the search from scratch. No
  duplicate row is left behind, but the search executes twice (at-most-once
  rows, at-least-once execution). ACCEPTABLE, no fix required.
- Restart while **two ticks overlap** (tick longer than interval): both ticks
  observed the user as due → duplicate runs. This was the proven gap; fixed
  for the single-process case (see Step 3). No live before/after row counts
  exist (Docker down); the deterministic concurrent-tick test is the evidence.

## Step 2: Idempotency probe — DUPLICATION PROVEN (no guard, by design)

Test: `TestRestartIdempotencyProbe::test_double_run_for_user_creates_duplicate_runs`

`run_for_user()` unconditionally inserts a new `SearchRun` row
(`src/search/service.py:43-49`) — there is no `(user, period)` idempotency
guard (`search_runs` has no period/unique key; `SearchRun` model has no
`scheduled_for` column at all).

Counts (throwaway DB, offline aggregator, 1 due user):

| Table / metric | After 1st `run_for_user` | After 2nd `run_for_user` | Delta of 2nd run |
|---|---|---|---|
| `search_runs` rows for user | 1 | **2** | **+1 (duplicate)** |
| `jobs` / `user_job_states` | 0 | 0 | +0 (aggregator returned []) |
| notifications / events | 0 | 0 | +0 (no Telegram config) |

Verdict: second invocation creates a duplicate `SearchRun`. Sequential ticks in
production normally avoid this because the first run advances `next_run_at`,
but any concurrent/overlapping invocation path duplicates. No source fix
applied here: adding a `(user_id, scheduled_for)` uniqueness guard would be a
schema/migration change, deliberately out of scope for this hardening-only task
(see follow-up issue below).

## Step 3: Two-instance probe + smallest fix

Test: `TestRestartIdempotencyProbe::test_concurrent_ticks_both_process_same_due_user`

Two ticks with independent sessions (what two scheduler containers would each
hold) both observe the user as due — `get_due_users()`
(`src/search/service.py:165-178`) claims nothing — so both run the search:

- `probe_calls` count after two concurrent ticks: **2 (both processed)**.
  Cross-process duplication mechanism PROVEN at code level. Live
  `--scale scheduler=2` was not run (Docker down). Note: this probe exercises
  `PersonalizedScheduler` (`src/scheduler/personalized_scheduler.py`); the
  applied overlap-skip guard lives in `StandaloneScheduler`
  (`src/worker/scheduler.py`) — same claim path (`get_due_users`), but separate
  processes are still unguarded, hence the 1-replica rule below.

Red result → smallest fix applied (hardening only, no rebuild, single file):

- `src/worker/scheduler.py`: `StandaloneScheduler._tick()` now checks a
  `_tick_running` re-entrancy flag and **skips** an overlapping tick with a
  warning; the previous body moved verbatim to `_run_tick()`, and the flag
  resets in a `finally` (exception-safe). A skip (not a lock) is used so a
  wedged tick's successor still terminates promptly and sequential ticks are
  unaffected. This fixes **same-process** overlap (the real APScheduler hazard
  when a tick outlasts `SCHEDULER_INTERVAL_MINUTES`).
- New tests `TestWorkerSchedulerOverlapGuard`:
  - `test_overlapping_ticks_second_is_skipped` — concurrent `gather()` on one
    instance → `probe_calls == 1`. (This test **failed before the fix** with
    count == 2, confirming the gap; passes after.)
  - `test_sequential_ticks_both_run` — two sequential ticks → count == 2
    (guard does not suppress normal ticks).

Limitation (honest): the flag is **per-process**. Two scheduler containers
(`--scale scheduler=2`) each hold their own flag and can still double-process
the same due user. Fixing that needs distributed coordination — out of scope
(NO distributed-scheduler rebuild). Follow-up issue text:

> **[scheduler] Distributed mutual exclusion for multi-instance ticks.**
> The in-process overlap guard (REL-008) does not cover `--scale scheduler=2`:
> `get_due_users()` claims nothing, so two containers can both process the same
> due user and insert duplicate `search_runs`. Options: PG advisory lock around
> the tick, `SELECT … FOR UPDATE SKIP LOCKED` claim on due-preference rows, or a
> `UNIQUE(user_id, scheduled_for)` key on `search_runs` + `IntegrityError`
> catch. Include a two-instance concurrency test when Docker-live probing is
> available. Until then, operate the scheduler at **exactly 1 replica**.

## Verdict: PARTIALLY HARDENED + LIMITATION

- Single-process overlapping ticks: FIXED (skip guard + 2 tests).
- Restart after completed tick / crash-mid-tick retry: SAFE by analysis.
- Direct double-invocation / multi-instance concurrent ticks: still UNSAFE —
  no idempotency key; operate at 1 replica; see follow-up issue above.
- Full suite: `tests/test_scheduler_concurrency.py` — **9 passed**.

pytest run with `.env` moved aside (tests must use throwaway SQLite, never live
PG); `.env` restored immediately afterwards and never committed.
