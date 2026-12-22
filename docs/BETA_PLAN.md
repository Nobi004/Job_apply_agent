# CareerOS: one-month free beta plan, written as task cards for small models

## Context

You want to:
- give CareerOS free for one month to friends and others and collect feedback;
- measure whether it gets **you** more interviews.

Paid launch comes later. Billing is already off in production (`src/api/routes/billing.py`, `_billing_enabled()`).

**Live system:** Vercel frontend → FastAPI on the Pipra VPS running `src.api.main:app` (`Dockerfile:63`).

**Your rules:**
- every item is a small feature;
- subagents build and check it;
- evidence (rows, source, test) before anything is "done";
- small models do the work, to save tokens.

So every feature is a **task card** that a small model can follow without guessing.

---

## 1. Who does what (token plan)

| Role | Model | Job |
|---|---|---|
| Orchestrator (main session) | Sonnet is enough once this plan is approved | Hands one card to a build agent, reads the two reports, opens the PR. Doesn't re-read whole files. |
| Build agent | `sonnet` (Python, SQL, React logic); `haiku` for cards marked **[haiku]** (config, copy, static pages) | Follows one card. `isolation: worktree`, branch `feat/<id>-<slug>` from `main`. |
| Check agent | `haiku` | Reads the diff, re-runs the card's commands, ticks the card's checklist, reports pass/fail with output |
| You | — | Steps marked **You** (accounts, keys, one-click settings) |

**Token rules for agents:**
- Read only the files and line ranges the card names, plus whatever a failing test points to.
- No repo-wide exploration.
- If the code doesn't match the card (a line moved, a function is missing), **stop and report**. Don't guess.
- Don't run the full test suite: it's slow. Run only the card's test file, `ruff check src/`, and the frontend checks when the card touches the frontend.
- Report at most 30 lines: changed files, commands with their last output lines, checklist ticks.

**Phase 2 and 3 cards:** at the start of each phase the orchestrator expands that phase's rows into full cards in this format. They depend on files that Phase 1 creates, so writing them now would go stale.

## 2. Standard commands (from `.github/workflows/ci.yml`)

```
pip install -r requirements.txt -r requirements-dev.txt ruff   # once per worktree
ruff check src/
PYTHONPATH=src pytest tests/<card test file> -q -p no:cacheprovider
alembic heads            # must print exactly one "(head)" when the card adds a migration
cd frontend && npm ci && npm run lint && npm run typecheck && npm run build   # frontend cards
```

- Tests import as `from src.… import …`, with fixtures from `tests/conftest.py`.
- The CI Postgres job runs `alembic upgrade head` and is the proof for migrations.

## 3. Prompts the orchestrator sends

**Build agent:**
> You are implementing task card `<ID>` of CareerOS in your worktree (branch `feat/<id>-<slug>` from `main`). Card: `<paste card>`.
> 1. Write the test file and tests the card names; run them and confirm they FAIL.
> 2. Make only the changes the card lists, only in the files it lists.
> 3. Run the card's commands until they pass.
> 4. Commit with message `<id>: <title>`.
>
> If anything in the code differs from the card, stop and report instead of guessing. Never read or print `.env` files. Report (max 30 lines): files changed, each command plus its last 5 output lines, and the card's checklist with ✔/✘.

**Check agent:**
> Check task card `<ID>`. Card: `<paste>`. Branch: `<branch>`.
> Run `git diff main...<branch> --stat`, then read only the changed files. Confirm:
> - every checklist item is met;
> - no file outside the card's list changed;
> - the tests named in the card exist and assert what the card says.
>
> Re-run the card's commands. Report PASS or FAIL per checklist item, with command output (max 30 lines).

---

## Phase 0: safety (days 1–3)

**You steps** (I give exact clicks; a haiku check agent verifies each one):

| ID | Step | Evidence |
|---|---|---|
| F1 | Rotate the Google OAuth client secret; update it on the VPS; delete the old one | Google sign-in works on live (screenshot); old secret deleted |
| F2 | Vercel: remove `NEXT_PUBLIC_DEMO_LOGIN`. VPS: `DEMO_LOGIN_ENABLED=false` | `curl -X POST <live>/api/auth/demo-login` returns 404 |
| P4 | Admin pause `generation` **on** until P1 and P2 merge. Both generate routes already check it (`routes/applications.py:434`, `:531`). | Generate on live returns 503 "paused" |
| F5 | Put the R2 keys in `/etc/careeros/.env.prod`; schedule `scripts/backup_cron.sh` nightly | R2 has `nightly/<date>/db.dump`. `scripts/restore.sh` into a scratch DB gives `alembic current` = head, and the row counts of `users` and `applications_v2` match live. |
| F6 | Set `SENTRY_DSN` on the VPS (wired at `src/api/main.py:175`) | A test exception shows in Sentry |
| F7 | UptimeRobot monitor on `<live>/api/health` | An alert arrives on a forced failure |

### Card M0: switch off the old connector (sonnet)
- **Why:** `src/integrations/oauth.py:342` returns `jwt_access_token`, a normal session JWT with no `purpose` field. `src/api/deps.py:106/142` treats a missing `purpose` as `"access"`, so a connector gets full account access.
- **Files:**
  - `src/integrations/oauth.py`
  - `src/api/routes/integrations.py` (line 80, field `jwt_access_token`)
  - `src/api/main.py` (lines 206–211, the integration routers)
  - `src/config.py` (or wherever `get_settings` lives)
  - new `tests/test_m0_connector_lockdown.py`
- **Change:**
  1. Delete the `jwt_access_token` creation and its key from `_issue_tokens` (`oauth.py:342, 352`) and the response field (`integrations.py:80`).
  2. Add the setting `CONNECTORS_ENABLED` (bool, default `False`).
  3. In `main.py`, include `integrations_router`, `integrations_schema_router` and `mcp_router` only when it's true. Keep `integration_logs_router`.
- **Tests:**
  - `test_token_response_has_no_jwt`
  - `test_mcp_route_404_when_disabled`
  - `test_gpt_actions_route_404_when_disabled`
- **Checklist:**
  - [ ] `grep -r jwt_access_token src/` finds nothing
  - [ ] the 3 tests pass
  - [ ] `tests/test_oauth_pkce_enforcement.py` and `tests/test_mcp_endpoint.py` pass with `CONNECTORS_ENABLED=true` set in their fixtures

### Card P1: cover letters use only the requesting user's details (sonnet)
- **Why:**
  - `src/apply/cover_letter.py:29` does `session.query(CandidateProfile).first()`, so any user can get another user's name, email and phone.
  - The template hard-codes the owner's links (`cover_letter.py:52`).
  - Both generators write `cover_letter_{company}` files that overwrite between users (`routes/applications.py:575-580`, `cover_letter.py` output).
- **Files:** `src/apply/cover_letter.py`, `src/api/routes/applications.py` (510–600), new `tests/test_p1_cover_letter_isolation.py`.
- **Change:**
  1. `_candidate_signature` and `CoverLetterGenerator.generate` take a required `user_id` and query `filter_by(user_id=user_id)`. `CandidateProfile.user_id` exists (`src/models/candidate.py:23`).
  2. No profile → placeholders.
  3. Replace line 52 with the user's own links from their profile, or remove the line.
  4. Output path becomes `data/cover_letters/<user_id>/<application_id>.<ext>` in both engines.
  5. The route passes `user_id`.
- **Tests:**
  - `test_letter_never_contains_other_users_contact`: two users with profiles
  - `test_no_hardcoded_owner_links`
  - `test_two_users_same_company_get_separate_files`
- **Checklist:**
  - [ ] `grep -n "Nobi004\|\.first()" src/apply/cover_letter.py` finds nothing unsafe
  - [ ] 3 tests pass
  - [ ] the existing `tests/test_cover_letter_template.py` passes

### Card P2: turn off the single-user CV generator until C6 (sonnet)
- **Why:**
  - `src/apply/resume_generator.py:9-10` uses the owner's `resume.config.infosys.js`.
  - `:32` renames the owner's DOCX; `:29` writes `{company}_resume.docx`, which is shared across users.
  - The Docker image has no Node (`Dockerfile:36-41`), so it can't work on live anyway.
- **Files:** `src/api/routes/applications.py` (~420–507, `generate-resume`), `src/integrations/services.py` (`generate_resume` around line 252), `src/config.py`, new `tests/test_p2_legacy_resume_off.py`.
- **Change:**
  1. Add the setting `LEGACY_RESUME_GENERATOR_ENABLED` (default `False`).
  2. When it's false, `generate-resume` returns 503 `"CV builder is being rebuilt"` **before** calling `guard()`, so no quota is used.
- **Tests:**
  - `test_generate_resume_returns_503_by_default`
  - `test_no_quota_consumed_when_disabled`
- **Checklist:**
  - [ ] 2 tests pass
  - [ ] `ResumeGenerator` isn't imported when the flag is off

### Card P3: quota on ATS routes, safe document paths (sonnet)
- **Correction to the earlier plan:** `/ats/*` **does** require login (`src/api/main.py:200`). The real gaps:
  - `/ats/check|scan|optimize|skill-gap` (`routes/ats.py:30,112,128,153`) never call the `ats.scan_completed` meter.
  - `POST /{app_id}/documents` (`routes/applications.py:207-221`) stores any `file_path` the client sends.
- **Files:** `src/api/routes/ats.py`, `src/api/routes/applications.py` (207–221), new `tests/test_p3_ats_quota_doc_paths.py`.
- **Change:**
  1. Wrap each ATS handler with `guard` / `settle_success` / `settle_failure` from `src/entitlements` (same pattern as `applications.py:449, 483`).
  2. In `add document`, resolve the path and reject it with 400 unless it is inside `data/` under that user's folder, or is an R2 key with the `users/<user_id>/` prefix.
- **Tests:**
  - `test_ats_scan_counts_meter`
  - `test_document_path_outside_user_dir_rejected`
  - `test_document_path_traversal_rejected` (`../../etc/passwd`)
- **Checklist:** [ ] 3 tests pass; [ ] `tests/test_ats_scanner.py` passes.

### Card N1: Telegram linking by one-time code (sonnet)
- **Why:** `src/telegram_bot.py:79-102` links any chat to whatever `user_id` is in `/start user_<id>`. `routes/telegram.py:91` builds that link.
- **Files:** new model `src/models/telegram_link_code.py` (`id`, `user_id` FK, `code_hash` unique, `expires_at`, `used_at`), a new Alembic migration, `src/api/routes/telegram.py` (75–102), `src/telegram_bot.py` (70–110), new `tests/test_n1_telegram_link_code.py`.
- **Change:**
  1. The deep-link route creates a 32-character `secrets.token_urlsafe` code, stores its SHA-256 hash with a 10-minute expiry, and returns `?start=link_<code>`.
  2. The bot accepts only `link_<code>`: hash it, find a row that isn't used or expired, set `used_at`, then link the chat.
  3. `user_` arguments get "This link is outdated, create a new one in CareerOS".
  4. The migration also sets `connected=False` on every existing `UserTelegramConfig`, so everyone links again.
- **Tests:**
  - `test_user_prefix_links_nothing`
  - `test_code_links_once`
  - `test_code_second_use_fails`
  - `test_expired_code_fails`
- **Checklist:**
  - [ ] 4 tests pass
  - [ ] `alembic heads` shows one head
  - [ ] `tests/test_telegram.py` and `tests/test_telegram_journey.py` pass, updated only for the new link format

### Card J0: measure the current search (sonnet)
- **Files:** `src/search/aggregator.py` (74–104), `src/search/service.py`.
- **Change:** log one JSON line per source (`source`, `seconds`, `jobs`, `error`) and one total line per run. Nothing else changes.
- **Test:** `tests/test_j0_timing_logs.py::test_each_source_logs_timing`, using fake scrapers.
- **Evidence:** after deploy, you run 3 searches; the check agent turns the `docker logs` lines into the **before** table.

---

## Phase 1: beta core (about 2 weeks), then invite testers

Order:
- **J1 first.** J2, J3, J9, J11 and J12 depend on it.
- C4 → C5 → C6 → C7 → C12.
- T1 → T2 → T3; T4 after T1.
- N2 → N3 / N4 / N5 → N7.
- Beta basics run in parallel with everything.

### Card J1: new job tables (sonnet)
- **Files:** new models in `src/models/` for `jobs`, `job_sources`, `companies`, `user_job_state` and `source_runs`; one migration; new `tests/test_j1_job_schema.py`.
- **Columns:**
  - `companies`: id, name, normalized_name (unique), domain, careers_url, ats_type, ats_slug.
  - `jobs`: id, company_id, title, normalized_title, location, remote (bool), employment_type, description, apply_url, apply_url_clean, employer_email (nullable), salary_text, posted_at, first_seen_at, last_seen_at, expires_at, status (active/expired/hidden/review), trust_score (int), dedup_key (unique), canonical_source, search_vector (Postgres `tsvector` with a GIN index; on SQLite a plain text column).
  - `job_sources`: id, job_id, source, source_job_id, url, raw_json, seen_at; unique on (source, source_job_id).
  - `user_job_state`: user_id, job_id (composite PK), fit_score, fit_reasons JSON, saved, ignored, application_id.
  - `source_runs`: id, source, started_at, finished_at, status, fetched, new, updated, errors, cost_usd.
- **Data move:** the migration copies the `jobs_v2` rows into `jobs` and `job_sources`. `applications_v2.job_id` keeps pointing at `jobs_v2` until J2; add the column `jobs.legacy_id` for mapping.
- **Tests:**
  - `test_tables_create`
  - `test_dedup_key_unique`
  - `test_source_unique`
  - `test_migration_copies_rows`: seed 5 `jobs_v2` rows, migrate, expect 5 `jobs` rows
- **Checklist:** [ ] tests pass; [ ] one head; [ ] CI Postgres job green.

### Card J2: search reads only the database (sonnet)
- **Files:** `src/api/routes/search.py`, new `src/search/db_search.py`, `frontend/src/lib/api.ts` (around line 1214, `/search/now`), the Jobs page, new `tests/test_j2_db_search.py`.
- **Change:**
  1. `db_search(user_id, q, remote, location, min_score, posted_within_days, limit, offset)` queries `jobs` with `status='active'`. It uses `search_vector @@ plainto_tsquery` on Postgres and `ILIKE` on SQLite, joined to `user_job_state` for the score.
  2. `/search/now` becomes `GET /search?…` and calls `db_search`. No scraper imports.
  3. The frontend calls the new endpoint and drops the 30 s scrape wait.
- **Tests:**
  - `test_search_makes_no_outbound_http`: patch `httpx` and `aiohttp` to raise
  - `test_filters_applied`
  - `test_expired_hidden`
  - `test_speed_10k_rows_under_300ms`: Postgres only, skipped on SQLite
- **Checklist:** [ ] tests pass; [ ] the frontend checks pass; [ ] `grep -n "scrapers" src/api/routes/search.py` finds nothing.

### Card J3: collector runner (sonnet)
- **Files:** new `src/collectors/runner.py`, `src/collectors/base.py`, config `config/sources.yaml`, new `tests/test_j3_runner.py`.
- **Change:**
  1. `BaseCollector.fetch() -> list[RawJob]`.
  2. The runner runs enabled collectors at the same time with `asyncio.wait_for(timeout=source.timeout_s)`, writes a `source_runs` row per collector, and sends results to `ingest(raw_jobs)` (J9).
  3. In `sources.yaml`, Facebook, LinkedIn-unofficial, Wellfound and YC are `enabled: false`.
- **Tests:**
  - `test_hung_source_cut_off_others_finish`
  - `test_disabled_source_never_called`
  - `test_source_run_row_written`
- **Checklist:** [ ] tests pass.

### Card J4: employer job-site collectors (sonnet)
- **Files:** `src/collectors/greenhouse.py`, `lever.py`, `ashby.py`, `smartrecruiters.py`, `config/companies.yaml` (start with 30 companies you pick), recorded JSON samples in `tests/fixtures/ats/`, new `tests/test_j4_ats_collectors.py`.
- **Change:** each collector calls the public board endpoint for each company in `companies.yaml` and maps the result to `RawJob`. Reuse any parsing in `tests/test_ats_adapters.py`'s target module, if one exists.
- **Tests:** one mapping test per collector, from its fixture.
- **Checklist:** [ ] 4 tests pass; [ ] after deploy, one live `source_runs` row per collector (check agent queries the DB).

### Card J5: RemoteOK and Remotive within their terms (sonnet)
- **Files:** `src/collectors/remoteok.py`, `src/collectors/remotive.py`, new public page `frontend/src/app/remote-jobs/page.tsx`, new `tests/test_j5_feeds.py`.
- **Rules:**
  - Remotive: at most 4 fetches a day, enforced through `source_runs`.
  - Every Remotive job shows "via Remotive" and links to the Remotive listing.
  - The public page needs no login, has `<meta name="robots" content="noindex">`, and has no JobPosting JSON-LD.
  - RemoteOK: attribution link.
- **Tests:**
  - `test_fifth_remotive_fetch_refused`
  - `test_remotive_job_has_attribution_url`
- **Checklist:** [ ] tests pass; [ ] the frontend checks pass; [ ] the page source shows `noindex` (curl on preview).

### Card J9: dedup and ingest (sonnet)
- **Files:** new `src/collectors/ingest.py`, `src/utils/helpers.py` (16–21, the current dedup key), new `tests/test_j9_dedup.py`.
- **Order:**
  1. (source, source_job_id)
  2. cleaned apply URL (remove tracking parameters)
  3. `normalized company|normalized title|normalized location`
  4. inside the same company, description similarity ≥0.9 (`rapidfuzz` token_set_ratio)
- **Canonical precedence:** ats > careers_page > feed > apify > user_import. Every match adds a `job_sources` row and updates `last_seen_at`.
- **Bulk:** a single commit per batch.
- **Tests:**
  - `test_three_sources_one_job`
  - `test_precedence_ats_wins`
  - `test_tracking_params_ignored`
  - `test_batch_single_commit` (count commits)
- **Checklist:** [ ] tests pass.

### Card J11: expiry (sonnet)
- **Files:** `src/collectors/expiry.py`, new `tests/test_j11_expiry.py`.
- **Rules:**
  - Missing from 2 complete employer-API runs of its source → `expired`.
  - 30 days after `first_seen_at` with no newer sighting → `expired`.
  - Saved jobs get a daily HEAD/GET on `apply_url`; a 404 or 410 → `expired`.
- **Tests:** one per rule, using `freezegun`.
- **Checklist:** [ ] tests pass.

### Card J12: fit scoring per user (sonnet)
- **Files:** `src/matching/personalized_scorer.py` (line 37, the tokenizer), `src/search/strategy.py` (146–158), new `src/matching/score_jobs.py`, `src/repositories/job_repo.py` (30–42), new `tests/test_j12_scoring.py`.
- **Change:**
  1. Keywords come from target roles only, at most 5.
  2. The tokenizer splits on commas, "and" and "/", and doesn't split on spaces inside a skill.
  3. `score_jobs(user_id)` scores the top 300 active jobs from the full-text match and upserts `user_job_state`.
  4. `job_repo` stops writing fit fields onto shared rows.
- **Tests:**
  - `test_max_five_keywords`
  - `test_tokenizer_three_skills`
  - `test_scores_stored_per_user_not_shared`
- **Checklist:** [ ] tests pass.

### Card C4: AI provider layer (sonnet)
- **Files:** `src/ai/providers/__init__.py` (fix line 37/46: the Ollama URL used as the OpenAI `base_url`), new `src/ai/providers/groq.py` and `cloudflare.py`, `src/ai/client.py`, `src/api/routes/resumes.py` (89–92), `src/ats/ats_scanner.py:163`, `resume_optimizer.py:120`, `jd_parser.py:88`, new `tests/test_c4_providers.py`.
- **Change:**
  1. Provider order comes from the env `LLM_CHAIN=groq,cloudflare`.
  2. Untrusted text goes inside `<untrusted_job_description>…</untrusted_job_description>`, with a system line saying it is data.
  3. Length caps: job description 6,000 characters, edit note 300.
  4. A `redact_pii()` step removes email, phone and URLs before the request.
  5. Output is checked against a pydantic schema.
  6. Fix the three `json.loads(LLMResponse)` calls to use `.content`.
  7. `resumes.py` uses the shared client.
- **Tests:**
  - `test_fallback_to_cloudflare_on_groq_error`
  - `test_prompt_has_no_email_or_phone`
  - `test_bad_schema_rejected`
  - `test_jd_truncated_6000`
- **Checklist:** [ ] tests pass; [ ] `tests/test_ats_scanner.py` passes.

### Card C5: generation pipeline with validator (sonnet)
- **Files:** `src/candidate/evidence_selector.py` (or wherever `EvidenceSelector` lives; fix its data shape), new `src/documents/generate.py`, `src/documents/validator.py`, new `tests/test_c5_pipeline.py`.
- **Flow:**
  1. Select 6–10 facts, each with an id.
  2. The AI returns `{"bullets":[{"text":..,"fact_ids":[..]}], "summary":..}`.
  3. The validator rejects any bullet that cites an unknown fact id, names a skill, employer or number not in its cited facts, uses a banned phrase (`config/banned_phrases.txt`), or breaks the schema.
  4. On rejection: retry once, then use the original fact text.
- **Tests:**
  - `test_invented_skill_rejected_and_replaced`
  - `test_unknown_fact_id_rejected`
  - `test_banned_phrase_removed`
  - `test_retry_then_fallback`
- **Checklist:** [ ] tests pass.

### Card C6: rendering (sonnet)
- **Files:** new `src/documents/render.py`, `src/documents/templates/{classic,modern,compact}.html.j2`, `requirements.txt` (add `weasyprint`, `python-docx` if missing), `Dockerfile` (WeasyPrint system packages), delete `src/apply/resume_generator.py` and its route branch (P2's flag goes with it), new `tests/test_c6_render.py`.
- **Tests:**
  - `test_pdf_roundtrip_has_all_sections` (using `pypdf`)
  - `test_docx_opens`
  - `test_autoescape_blocks_html`
- **Checklist:** [ ] tests pass; [ ] the `docker build` CI job is green.

### Card C7: documents and versions (sonnet)
- **Files:** new model `documents` (id, user_id, application_id, kind, template, content JSON, version, locked_at), migration, `src/documents/repo.py`, new `tests/test_c7_documents.py`.
- **Tests:**
  - `test_edit_locked_creates_new_version`
  - `test_user_cannot_read_other_users_document`
- **Checklist:** [ ] tests pass; [ ] one head.

### Card C12: quota and cache (sonnet)
- **Files:** `src/entitlements/__init__.py` (add the meter `section.rewritten`; set the beta daily limits: resume 5, cover_letter 5, section 20), new `src/documents/cache.py` (key = sha256 of profile_hash, job_id, template and model), new `tests/test_c12_quota_cache.py`.
- **Tests:**
  - `test_sixth_cv_refused`
  - `test_21st_rewrite_refused`
  - `test_cache_hit_same_inputs`
  - `test_cache_miss_when_model_changes`
- **Checklist:** [ ] tests pass.

### Card T1: 8 stages (sonnet)
- **Files:** `src/models/application.py` (21–91), new `src/applications/stages.py`, `frontend/src/components/applications/ManualStatus.tsx` (14–15), new `tests/test_t1_stages.py`.
- **Change:**
  1. `STAGES = [saved, preparing, applied, screening, interview, final, offer, closed]` with a mapping to `ApplicationStatus`:
     - saved = discovered / qualified / shortlisted
     - preparing = prepared / ready_to_apply / waiting_for_review / approved
     - applied = applied / submitted / verified
     - screening = screening
     - interview = interview / technical
     - final = final
     - offer = offer / accepted
     - closed = rejected / withdrawn
  2. `move_to_stage(app, stage, trigger=USER_ACTION)` bypasses `_VALID_TRANSITIONS` only for user moves, still records an `ApplicationEvent`, and sets `applied_at` / `interview_at` / `offer_at` when first entering those stages.
  3. Add a `closed_reason` column (rejected / withdrawn / no_reply) with a migration.
  4. Add the API route `POST /applications/{id}/stage`.
  5. The frontend dropdown lists the 8 stages.
- **Tests:**
  - `test_mapping_covers_all_statuses`
  - `test_applied_to_interview_sets_interview_at`
  - `test_move_writes_event`
  - `test_agent_trigger_still_validated`
- **Checklist:** [ ] tests pass; [ ] the frontend checks pass.

### Card T2: apply kit page (sonnet)
- **Files:** new `frontend/src/app/(dashboard)/apply/[id]/page.tsx`, `frontend/src/app/(dashboard)/jobs/[id]/page.tsx` (the Apply button at 262 creates or fetches the application, then routes to `/apply/<id>`), new backend route `GET /applications/{id}/kit` (job, trust, apply method, documents, profile copy fields), `POST /applications/{id}/apply-opened`, new `tests/test_t2_kit.py`.
- **Apply method detection:**
  - `mailto` or `employer_email` → email
  - an employer job-site host (greenhouse, lever, ashby, smartrecruiters) → the employer's own form
  - `bdjobs.com` → Bdjobs
  - `linkedin.com` → LinkedIn
  - anything else → website
- **Tests:**
  - `test_kit_returns_only_own_application`
  - `test_apply_method_detection` (parametrised)
  - `test_apply_opened_records_time`
- **Checklist:** [ ] tests pass; [ ] the frontend checks pass; [ ] a browser walkthrough on the preview with screenshots (check agent).

### Card T3: "Did you apply?" (sonnet)
- **Files:** the apply page (`visibilitychange` → modal after `apply-opened`), `POST /applications/{id}/apply-answer {yes|not_yet|couldnt, reason}`, new `tests/test_t3_did_you_apply.py`.
- **Yes:** `move_to_stage(applied)`, locks the linked `documents` versions, and creates the follow-up reminder (N2 outbox event `followup.due`, 7 days out).
- **Tests:**
  - `test_yes_sets_applied_and_locks_docs`
  - `test_couldnt_stores_reason`
  - `test_not_yet_changes_nothing`
- **Checklist:** [ ] tests pass; [ ] the modal appears in the browser after returning to the tab.

### Card T4: board and list (sonnet)
- **Files:** `frontend/src/app/(dashboard)/applications/page.tsx`, new `frontend/src/components/applications/Board.tsx` (use `@dnd-kit/core` if it's already in `package.json`; otherwise native HTML5 drag and drop, with no new dependency).
- **Checklist:**
  - [ ] the frontend checks pass
  - [ ] browser: drag a card from Applied to Interview, reload, and it stays there
  - [ ] the list view's filters still work

### Card N2: notifications and outbox (sonnet)
- **Files:**
  - new model `notifications` (id, user_id, kind, title, body, url, read_at, created_at)
  - new `notification_deliveries` (id, notification_id, channel, status, attempts, last_error, sent_at, dedupe_key unique)
  - migration
  - `src/notifications/service.py`: `notify(session, user_id, kind, title, body, url, dedupe_key)` writes a notification plus pending deliveries **in the caller's transaction**
  - `src/notifications/worker.py`: sends pending deliveries, retries up to 5 times with backoff
  - new `tests/test_n2_outbox.py`
- **Tests:**
  - `test_notify_in_same_transaction_rolls_back`
  - `test_failed_send_retries_then_failed`
  - `test_dedupe_key_no_double_send`
- **Checklist:** [ ] tests pass; [ ] the existing `tests/test_notifications.py` passes.

### Card N3: in-app feed (sonnet)
- **Files:** `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all` (in `src/api/routes/notifications.py`); the bell in `frontend/src/app/(dashboard)/layout.tsx` (today it links to `/settings`); new `frontend/src/app/(dashboard)/notifications/page.tsx`; new `tests/test_n3_feed.py`.
- **Tests:** `test_unread_count`, `test_cannot_read_other_users`.
- **Checklist:** [ ] tests pass; [ ] the frontend checks pass; [ ] in the browser the count drops after reading.

### Card N4: channels set up (haiku for the compose part, sonnet for the code)
- **Files:** `docker-compose.yml` (web 67–134, bot 180–234, scheduler 235–274), `docker-compose.pipra.yml`, `src/notifications/email_service.py`, the email test route (find it with `grep -rn "smtp.gmail.com" src/`), new `tests/test_n4_channels.py`.
- **Change:**
  1. Add `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` and `SMTP_FROM` to web, bot and scheduler.
  2. Add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_ENABLED` to the scheduler.
  3. The email test uses the settings, not a hard-coded host, and returns 502 with the error when the send fails.
- **Tests:**
  - `test_email_test_uses_settings_host`
  - `test_email_test_failure_returns_502`
  - extend `tests/test_prod_compose.py` to assert the env keys are present
- **You:** create a Brevo account (free, 300 emails a day) and put the SMTP values into `/etc/careeros/.env.prod`.
- **Checklist:** [ ] tests pass; [ ] a real test email arrives in your inbox (screenshot).

### Card N5: preferences (sonnet)
- **Files:** `src/models/notification.py` (`NotificationPreference`: add `kind`, `channel`, `enabled`, `quiet_start`, `quiet_end` with default 22:00–08:00 Asia/Dhaka), migration, `src/notifications/worker.py`, settings page, new `tests/test_n5_prefs.py`.
- **Tests:**
  - `test_digest_off_not_sent` (`digest_enabled` is honoured)
  - `test_quiet_hours_delay`
  - `test_in_app_always_on`
- **Checklist:** [ ] tests pass.

### Card N7: scheduler rebuilt (sonnet)
- **Files:** `src/worker/scheduler.py` (87–92 registers only `_tick`), `docker-compose.yml:256`, new `tests/test_n7_scheduler.py`.
- **Change:**
  1. Remove the per-user search tick.
  2. Register these jobs:
     - `collectors_ats` every 8 h
     - `collectors_feeds` 4 times a day
     - `expiry` daily
     - `score_and_match` after each collector run
     - `daily_digest` hourly, sending to users whose chosen hour is now
     - `reminders` every 15 min
     - `outbox_worker` every 1 min
  3. Matches scoring 85 or more go out instantly; at most 1 digest per user per day.
- **Tests:** `test_registered_jobs_exact`, `test_one_digest_per_day`.
- **Checklist:** [ ] tests pass.

### Beta basics cards
- **F8 [haiku] feedback button.**
  - Files: `frontend/src/app/(dashboard)/layout.tsx` (~line 98); env `NEXT_PUBLIC_FEEDBACK_URL`.
  - The button opens the URL in a new tab and is hidden if the env is empty.
  - Checklist: [ ] frontend checks pass; [ ] visible on Career Home, Jobs and Applications.
- **F9 [haiku] forms.**
  - Draft the weekly form (5 questions) and the end survey (8 questions, including "Would you pay ৳299 a month?") in `docs/beta/forms.md`.
  - **You** create them in Google Forms.
- **F10 [sonnet] PostHog.**
  - Files: `frontend/src/lib/analytics.ts`, provider in the root layout.
  - 5 events: `signup_completed`, `job_saved`, `apply_kit_opened`, `applied_confirmed`, `cv_generated`.
  - No personal data in event properties.
  - Checklist: [ ] the frontend checks pass; [ ] all 5 show in the PostHog live view (**You**: key).
- **F11 [haiku] privacy page.**
  - Files: `frontend/src/app/privacy/page.tsx` plus a footer link.
  - Content: what is stored, AI providers (Groq/Cloudflare, no training, zero data retention), Gmail use, deletion by request.
  - Checklist: [ ] builds; [ ] `/privacy` loads on the preview.
- **F12 [sonnet] beta report.**
  - Files: `scripts/beta_report.py` (read-only), `tests/test_f12_report.py`.
  - Per user and in total: applications, applied, response rate, interview rate, active days.
  - Test: on seeded data, the numbers match hand-written SQL.
- **F13 You.** Your applications and interviews from the last 2–3 months, entered through T8 (Phase 2) or written in `docs/beta/baseline.md` before day 1.

**Beta gate:** Phase 0 and Phase 1 are merged, and a check agent's end-of-phase run passes on the preview:
- the card tests in one run
- a browser walkthrough: sign up → search → apply kit → "Did you apply?" → board → notification
- then invite 15–30 testers

---

## Phase 2: beta weeks 1–2 (rows; expanded into cards at phase start)

| ID | Feature | Acceptance test |
|---|---|---|
| J6 | Apify central runs 2–3 times a week on the $5 plan:<br>• Bdjobs: `data-for-agents/bdjobs-jobs-scraper`, new jobs only, last 7 days, about $2.50/month<br>• LinkedIn: `valig/linkedin-jobs-scraper`, snippet + link, about $2/month<br>• `maxTotalChargeUsd` on each run; budget guard at $4.50/month | Recorded dataset test; guard refuses a run; live `source_runs` row with its cost |
| J7 | User imports: paste a link, forward alert emails to a personal address, Telegram forward; parsed by AI (public text only), then dedup | A pasted link or a forwarded alert creates or merges a job |
| J10 | Trust score:<br>• fee requests (bKash/Nagad/registration) → hidden<br>• penalties for WhatsApp-only contact, personal Gmail, etc.<br>• bands: ≥70 verified, 40–69 warning, <40 review | Sample fake and real ads |
| J13 | Saved-search matcher → N6 alerts | One notification per subscribed user |
| J14 | Remove one-query-per-row on saved jobs (`routes/search.py:291-298`) | Constant query count |
| J16 | Measure again vs J0 | Before/after table |
| C1 | Master profile facts (id, source, truth level); imports confirmed per item | Unconfirmed facts never used |
| C2 | Job description analysed once per job, shared between users | 2 users → 1 call |
| C3 | Fix `EvidenceSelector` | Real-shaped data test |
| C8 | Editor: section rewrite, save new fact, diff | Browser |
| C9 | Cover letter on the C5 pipeline, 250–350 words, company facts only from the job description or company record | Word count; no invented company facts |
| C10 | ATS scorer v2: taxonomy and synonyms, required vs preferred, PDF round-trip, anti-stuffing | Stuffing lowers the score |
| G1 | Employer email on the job (extracted or typed) | Pytest + migration |
| G2 | Encrypted Gmail token (Fernet) | Not plain; decrypts |
| G3 | "Connect Gmail" (`gmail.send`, offline, revoke). **You:** scope + up to 100 test users in testing mode | Mocked Google; browser connect/disconnect |
| G4 | Send service with the resume attached (`routes/resumes.py:123-129` `_load_resume_bytes`) | Mocked Gmail API request is correct |
| G5 | Apply-by-email screen: draft → preview → user clicks Send | First real send goes to your own address |
| G6 | 20 sends a day, audit log, application event, `outreach` pause, marks Applied | 21st refused; pause blocks |
| N6 | Events: matches, digest, "Did you apply?", follow-up 7 days, interview 24 h, document ready, Gmail result, weekly form | One test per event |
| N8 | Delivery log + admin view; Telegram 403 turns the channel off | Pytest |
| N9 | Web push (VAPID, service worker) | Push arrives with the tab closed (Chrome desktop and Android) |
| T5 | Application detail: timeline, locked versions, notes, contacts, interview `.ics` | `.ics` opens in Google Calendar |
| T6 | Next actions: follow up at 7 days, suggest "no reply" at 21 days (user confirms), prep 2 days before an interview | Frozen-clock tests |
| T7 | Forwarded employer reply → AI suggests a stage → user confirms | Nothing changes until confirmed |
| T8 | Quick add + CSV import | 10 rows → 10 applications |
| T9 | Results page: rates by source and CV version | Matches a SQL recount |

## Phase 3: beta weeks 3–4, AI assistant and MCP (rows; expanded into cards at phase start)

One tool layer, two doors: MCP (Claude and Grok, plus a ChatGPT app) and the in-app assistant. Every call is checked for: the user from the verified token, ownership, pause, quota and audit. Job-ad text is returned as data.

| ID | Feature | Acceptance test |
|---|---|---|
| M1 | `src/agent_tools/` registry: schema, read/write, scope, `readOnlyHint` / `destructiveHint` (reuse `src/integrations/tools.py`, fix `inputSchema`) | No cross-user access; paused or over-quota refused |
| M2 | Tools.<br>**Read:** search the database, job, profile, tracker, document, ATS.<br>**Write (confirmed):** save, create application, change stage, draft CV or letter, rewrite a section, draft email, note or reminder.<br>**Never:** submit, delete.<br>Replaces the broken `services.py:54, 252, 295, 448-460`. | One test per tool |
| M3 | OAuth 2.1 + PKCE S256, RFC 8414 + RFC 9728 metadata, CIMD + DCR, `resource` → `aud`, exact redirect URIs (replace `oauth.py:160-176`), consent screen, rotating refresh with reuse detection | One test per requirement |
| M4 | `mcp` 2.4.0 `MCPServer` mounted in FastAPI (session manager in the lifespan, `TransportSecuritySettings`), spec 2026-07-28; set `CONNECTORS_ENABLED=true` | A real client calls a tool; your Claude and Grok accounts connect |
| M5 | Connected apps page: activity log (fix `client="claude"` at `mcp_server.py:130`), Disconnect | Disconnected app gets 401 |
| M6 | In-app assistant: Groq `gpt-oss-120b` → Cloudflare `@cf/openai/gpt-oss-120b`; one tool at a time, at most 5 steps; confirm cards; daily limit | Fake-model test; nothing changes before confirm |
| M7 | Memory: conversations + rolling summary; long-term facts saved only after confirm | A job ad can't plant facts |
| G8 | AI-prepared send, with three locks:<br>1. confirmed **inside CareerOS** within 15 min<br>2. recipient is the job's saved employer email or one the user typed<br>3. G6 limits | No send without the in-app click; injected recipient refused |
| M8 | Attack test suite in CI (also covers C4) | All samples blocked |
| M9 | Claude and Grok connection guides | Check agent follows each from scratch |
| M10 | ChatGPT app (Apps SDK) submitted for review | Submission confirmation |
| C11 | "Sounds like you" style layer (truthful; no promise to beat detectors) | Banned phrases removed |
| J8 | schema.org JobPosting discovery on career pages | Saved-page tests |
| G7 | Google verification for more than 100 Gmail users (**You**, after the beta) | Approval email |

---

## Beta run, and how we judge it
- 15–30 testers in a group chat; weekly form; Friday review with `scripts/beta_report.py`, PostHog and Sentry. The top problems become new cards.
- End: 5–8 calls and the end survey.

| Measure | Good sign | Source |
|---|---|---|
| Active 2+ weeks | 50%+ | F12, PostHog |
| Usefulness | 4/5+ | Weekly form |
| Search response | <300 ms median, no outbound fetch | J2 tests, J16 |
| "Would pay" | 30%+ | End survey |
| Your interview rate | Above the F13 baseline | T9 / F12 |
| Emails without the in-app click | 0 | G6 audit log |
| Cross-user leaks | 0 | P1, M1, M8 |
| Apify spend | ≤ $5/month | `source_runs.cost_usd` |

## How this plan was checked

| Claim | Evidence |
|---|---|
| Live runs `src.api.main:app` | `Dockerfile:63`, `main.py:218` (corrected a subagent that read the Oracle compose file) |
| Connector JWT has full access | `oauth.py:342, 352`; `deps.py:106, 142` |
| Redirect checked by origin only | `oauth.py:160-176, 222` |
| MCP outdated and broken tools | `mcp_server.py:76, 112`; `tools.py:59`; `services.py:54, 252, 295`; `search_run.py:30` |
| Cover letter leak and hard-coded links | `cover_letter.py:29, 52`; route `applications.py:575-586` |
| Owner CV hard-coded; no Node in the image | `resume_generator.py:9-10, 21-32`; `Dockerfile:36-41` |
| Generate routes already check the pause | `applications.py:434, 531` |
| **ATS routes require login** (earlier claim corrected); no meter | `main.py:200`; `routes/ats.py:30, 112, 128, 153` |
| Document path accepted as sent | `applications.py:207-221` |
| Telegram link with no check | `telegram_bot.py:79-102`; `routes/telegram.py:91` |
| No SMTP in containers; no bot token in the scheduler; only the 5-min tick | `docker-compose.yml:90-92, 193-195, 247-256`; `src/worker/scheduler.py:87-92` |
| `digest_enabled` ignored on live | only read in `free_features.py:149` |
| 18 statuses, strict transitions; Apply only creates a row | `application.py:21-91`; `jobs/[id]/page.tsx:86, 262, 291` |
| CI test and lint commands | `.github/workflows/ci.yml:27-92` |
| Claude custom connectors on every plan (Free: 1); Grok for all users; ChatGPT custom MCP Business/Enterprise only; MCP spec 2026-07-28 (stateless, DCR deprecated); `mcp` 2.4.0 needs Python ≥3.11 | Official pages, fetched 2026-12-23 |
| Remotive terms; Apify prices and $5 plan; Groq/Cloudflare data handling; `gmail.send` sensitive with 100 test users | Read earlier this session |

**From subagents and not re-checked by me** (each card's failing-test-first step confirms its own item):
- the Groq gpt-oss limit of ~100 requests a day (check your console; Cloudflare takes the extra load)
- scraper retry details
- the unused Redis cache
- the rate limiter trusting `X-Forwarded-For`

**Not verified** (needs the VPS or a live run): real search timings (J0), the live `DEMO_LOGIN_ENABLED` value, whether a backup cron already exists, whether the R2 keys exist.

## Decisions recorded
- **Beta:** free for a month, free tiers only (Apify $5).
- **Job sources:**
  - Facebook, Wellfound, YC and the unofficial LinkedIn endpoint are off.
  - LinkedIn via Apify as snippet + link (risk accepted).
  - Remotive through the compliant public page.
- **AI:** Groq + Cloudflare. Quota: 5 CVs, 5 letters and 20 rewrites a day.
- **MCP:** Claude and Grok, plus a ChatGPT app. Old connector off now.
- **AI powers:** read, draft and confirmed writes, plus email sending behind the G8 locks.
- **Notifications:** Brevo; daily digest (85+ instant); web push.
- **Tracker:** 8 stages; replies detected by forwarding.
- **Models:** sonnet builds, haiku checks, haiku for [haiku] cards.

## After approval
1. Save the memories:
   - small features, subagent build + check, evidence before done
   - prefer small models with precise task cards
2. PR `docs/BETA_PLAN.md` with this plan.
3. Look for the "superpowers" skill in the plugin catalog and install it.
4. Phase 0:
   - send you the F1, F2, P4, F5, F6 and F7 steps;
   - launch the build agents for M0, P1, P2, P3, N1 and J0 in parallel: separate files, except P1, P2 and P3, which all touch `routes/applications.py` in different line ranges. **Run P1 → P2 → P3 one after another**, and M0, N1 and J0 in parallel with them.
