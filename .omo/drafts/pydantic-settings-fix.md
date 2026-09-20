# pydantic-settings-fix - Draft

## Status
awaiting-approval

## Intent
clear

## Review Required
false

## Classification
Trivial (single file, single line change)

## Summary
Fix Docker build failure: `pydantic-settings==2.9.1` is incompatible with `litellm==1.98.0` which requires `pydantic-settings>=2.14.1,<3.0`. One-line version bump in `requirements.txt`.

## Key Facts
- **litellm 1.98.0** requires: `pydantic-settings<3.0,>=2.14.1` (verified from PyPI metadata)
- **Current** `requirements.txt` line 30: `pydantic-settings==2.9.1`
- **Latest** pydantic-settings: `2.15.0` (released Aug 2026, verified from PyPI/GitHub releases)
- **Compatible**: `pydantic==2.13.4` (already in requirements.txt) works with pydantic-settings 2.15.0

## Approach
Single file edit: update `requirements.txt` line 30 from `pydantic-settings==2.9.1` to `pydantic-settings==2.15.0`.

## Decisions
- Use `pydantic-settings==2.15.0` (latest stable, satisfies litellm's `>=2.14.1` constraint)
- No other dependency changes needed
- No code changes required

## Components
| ID | Component | Status | Evidence |
|----|-----------|--------|----------|
| C1 | requirements.txt version bump | pending | line 30 |

## Approval Gate
- **Status**: awaiting-approval
- **Next action**: Write plan to `.omo/plans/pydantic-settings-fix.md`
