# Resume Library — Design Spec (APPROVED, pending file move to docs/)

> NOTE: full content reviewed and approved in chat. Move verbatim to
> `docs/superpowers/specs/2026-09-12-resume-library-design.md` once file
> writes reopen, then commit.

- **Date:** 2026-09-12
- **Status:** Approved design, awaiting implementation plan
- **Branch:** `feature/JAA-MVP-deploy-readiness` family (exact branch at implementation time)
- **App version:** stays `v0.2.0` (no bump, per standing owner decision)

## Decisions log (owner-approved)

1. Parsing engine: **cloud LLM first (when keys configured), local regex fallback**. Offline small model dropped — no Ollama, sidecar, or async queue.
2. Multi-resume semantics: **role-targeted set**, not linear versions.
3. ATS scope: **any resume × any job** (saved job or pasted JD).
4. Approach: resume library + profile merge (Option A). Options B/C rejected.

## 1. Background and motivation

No resume upload exists (verified: no UI, no endpoint). Profile is typed by hand; AI only generates outward. Users retype resumes; matching depends on typed effort; ATS runs only on generated docs. This spec adds inward flow: file → parsed data → profile → matching, scoring, per-application use.

## 2. Goals / non-goals

Goals: multi-upload PDF/DOCX/TXT; parse to structured data; human-confirmed profile merge; ATS on any pair; per-app resume choice; primary driving matching. Non-goals: OCR, antivirus, template designer, LinkedIn import, bulk import, SMS/TOTP.

## 3. Approaches considered

**A. Resume Library + profile merge (chosen).** First-class entities + parsed JSON + role tags + ATS history; confirm-import via `EvidenceStore`; ATS reuses scanner; per-app picker. **B. Thin upload folder (rejected)** — leaves auto-fit unmet. **C. Single active resume (rejected)** — can't hold role variants.

## 4. Data model (one migration)

New `resumes`: id, `user_id` FK CASCADE indexed, `label`, `role_tag`, `original_filename`, `mime`, `storage_path` (`data/resumes/{user_id}/{uuid}.{ext}`), `sha256`, `parsed_json` nullable, `parse_source` (`llm|local|pending`), `ats_last_score`, `ats_checked_at`, `is_primary`, timestamps. Primary enforced in app logic, not DB constraint. Add nullable `source_resume_id` FK on `application_documents`.

## 5. Upload pipeline

`POST /resumes` (multipart, verified users): 10 MB cap, pdf/docx/txt + magic bytes, SHA-256 dedup, uuid storage names. Extraction: `python-docx`, plain text, new **`pypdf` pin** (resolve via `pip index`, must pass `pip-audit`). Synchronous; response returns parsed preview. Nothing merges silently — ever.

## 6. Parse + confirm import

New `resume_parser` mirroring `jd_parser` (same client + prompt loader): cloud LLM or local regex (emails/phones/sections/skills, lower fidelity). Schema: contact/summary/skills[]/experience[]/education[]/projects[]. Confirm screen diffs vs profile; confirm merges via `EvidenceStore` (`INFERRED` → `USER_PROVIDED`); rejections discarded.

## 7. ATS anywhere

`POST /ats/check {resume_id, job_id? | jd_text?}` (exactly one required) reusing scanner + skill-gap: score + gaps + fixes. Writes back last score/time. No history table. JD capped at 20,000 chars.

## 8. Per-application attach

Workspace picker defaults to primary; generation uses chosen resume text as base; choice recorded on document row. Downloads unchanged.

## 9. Making resumes more useful

(a) Primary drives matching/digests. (b) Best-resume recommender per job. (c) Upload dedup. (d) Tailoring diff view. Excluded: OCR, ClamAV, designer, LinkedIn import.

## 10. Security and validation

Verified-only, per-user scoping from verified dependency; caps + types + magic bytes; uuid names; downloads as attachment; per-user LLM parse rate cap; PII-at-rest note (volume backup); strip secrets from parsed output.

## 11. Testing strategy

Unit (both engines on fixtures, dedup, merge promotion), integration (full flow on SQLite), abuse (oversize 413, bad type, cross-user 404-not-403, unauthenticated 401). `TESTING=true` conventions hold.

## 12. Delivery

Branch `feature/resume-library` (stacked after in-flight work), single PR to `develop`, additive migration, version `v0.2.0`, CHANGELOG `[Unreleased]`, terminal state = `develop` merge (no main merge/tags — owner). Gates: ruff/format/mypy/bandit/pip-audit, full pytest, fresh-PG chain run.

## 13. Explicitly deferred

Offline small-model parsing, OCR, antivirus, designer, LinkedIn import, bulk import, per-role versioning.

## 14. Open questions

None.
