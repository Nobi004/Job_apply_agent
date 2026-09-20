# Plan: Fix CI Dockerfile Path + Open PR

## Context
Feature branch `feature/JAA-MVP-deploy-readiness` is fully pushed (`96fca5a`) with all release-gate fixes. CI only triggers on pushes to `main`/`develop` and PRs targeting those branches. The CI workflow has one stale reference that will fail: line 110 builds the frontend Docker image using the old `Dockerfile.frontend` path, but the file now lives at `frontend/Dockerfile`.

## Decision
- Fix `.github/workflows/ci.yml` line 110: `docker build -f Dockerfile.frontend` → `docker build -f frontend/Dockerfile`
- Open PR from `feature/JAA-MVP-deploy-readiness` → `develop`

## Scope
- **In scope:** CI workflow file edit, git commit, push, PR creation
- **Must NOT have:** No other workflow changes, no code changes, no version bumps

---

## Todos

- [ ] 1. Fix `.github/workflows/ci.yml` line 110: change `docker build -f Dockerfile.frontend -t careeros-frontend:ci .` to `docker build -f frontend/Dockerfile -t careeros-frontend:ci frontend/`
  - **References:** `.github/workflows/ci.yml` line 110
  - **Acceptance:** `grep "Dockerfile.frontend" .github/workflows/ci.yml` returns zero matches; `grep "frontend/Dockerfile" .github/workflows/ci.yml` returns one match
  - **QA:** Run `grep` to confirm old path removed and new path present
  - **Commit:** `fix(ci): update frontend Docker build path to frontend/Dockerfile`

- [ ] 2. Push the fix to `feature/JAA-MVP-deploy-readiness`
  - **Acceptance:** `git log --oneline -1` shows the new commit; `git status` shows clean
  - **QA:** `git push origin feature/JAA-MVP-deploy-readiness`

- [ ] 3. Open PR from `feature/JAA-MVP-deploy-readiness` → `develop` with description referencing all release-gate fixes
  - **Acceptance:** PR URL returned; CI workflow is triggered on the PR
  - **QA:** Verify CI runs appear on the PR within ~60 seconds

---

## Final verification wave

- [ ] F1. CI workflow triggers on the PR and all jobs (backend, frontend, docker, integration) pass
- [ ] F2. No stale references to `Dockerfile.frontend` remain in the repository (`grep -r "Dockerfile.frontend" .` returns empty)
