# pydantic-settings-fix - Work Plan

## TL;DR (For humans)
Fix Docker build failure by updating `pydantic-settings` from `2.9.1` to `2.15.0` in `requirements.txt`. This resolves the dependency conflict with `litellm==1.98.0` which requires `pydantic-settings>=2.14.1`. Single file, single line change. No code modifications needed.

## Scope
- **IN**: Update `pydantic-settings` version in `requirements.txt`
- **OUT**: No other dependency changes, no code changes, no architecture modifications

## Verification strategy
- Re-run Docker build: `docker compose build --no-cache web`
- Verify dependency resolution completes without errors
- Confirm all existing tests still pass

## Execution strategy
Single todo, single file edit. No dependencies between tasks.

## Todos
- [ ] 1. Update pydantic-settings version in requirements.txt
  - **File**: `requirements.txt` line 30
  - **Change**: `pydantic-settings==2.9.1` → `pydantic-settings==2.15.0`
  - **Reason**: litellm 1.98.0 requires `pydantic-settings>=2.14.1,<3.0`
  - **Acceptance**: `docker compose build --no-cache web` completes successfully
  - **QA Happy**: Build succeeds, dependency resolution completes
  - **QA Failure**: If build still fails, check for other conflicting dependencies
  - **Evidence**: Docker build output shows successful dependency resolution
  - **Commit**: `fix: update pydantic-settings to 2.15.0 for litellm compatibility`

## Final verification wave
- [ ] F1. Verify Docker build completes without dependency errors
  - **Command**: `docker compose build --no-cache web`
  - **Expected**: Build completes successfully, no "ResolutionImpossible" errors
  - **Evidence**: Docker build output

## Commit strategy
Single commit: `fix: update pydantic-settings to 2.15.0 for litellm compatibility`

## Success criteria
- Docker build completes successfully
- No dependency resolution errors
- All existing functionality remains intact
