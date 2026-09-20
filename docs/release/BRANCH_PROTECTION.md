# Branch protection (develop + main)
- develop: require PR, required checks [backend, frontend, docker, integration-sqlite, integration-pg16], require branches up to date where appropriate, block force pushes, block deletion.
- main: require PR, all release checks, no direct push, block force pushes and deletion, deploy only after merge.
- Solo-dev: human approval optional; CI required (not optional).
- UI: Repo → Settings → Branches (or Rulesets) → Add classic branch protection rule → Branch name pattern `develop` (repeat for `main`) → check "Require a pull request before merging", "Require status checks to pass", select the 5 checks above, check "Block force pushes", "Do not allow bypassing".
- API alternative: gh api repos/Nobi004/Job_apply_agent/rulesets -f ... (record actual call if permitted).

Required-check display names to select in UI (from .github/workflows/ci.yml): `Backend (lint + format + typecheck + test)`, `Frontend (lint + build)`, `Docker (build + smoke test)`, `Integration (SQLite + API)`, `Integration (PostgreSQL 16)`.

## Outcome (2026-09-14, Task 6)

Step 2 — ruleset read attempt:

```text
$ gh api repos/Nobi004/Job_apply_agent/rulesets --paginate
{"message":"Not Found","documentation_url":"https://docs.github.com/rest/repos/rules#get-all-repository-rulesets","status":"404"}
gh: Not Found (HTTP 404)
```

Permission denied / endpoint not accessible with current token (HTTP 404 as expected). No ruleset was created or modified via API. UI recipe is the deliverable.

Step 3 — enforcement proof: protection is NOT confirmed active, so no trial push was made to develop or main (per brief: do NOT push to develop/main when protection is inactive). Enforcement proof pending human applying the ruleset.
