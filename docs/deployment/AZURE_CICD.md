# Azure demo CI/CD

Workflow: `.github/workflows/deploy-azure-demo.yml`.

The maintained application is synchronized on **`main`** and **`codex/azure-free-demo`**, preserving both branches' history. Pushes and pull requests targeting either branch run the free-app tests and frontend build. Only pushes or manual runs on `codex/azure-free-demo` can deploy, after all build gates pass. The Azure environment remains restricted to that release branch.

Legacy AWS and Render deployments and full-platform CI are manual-only. They do not run when the free Azure application is updated.

## Gates and deployment

- Run isolated demo tests and tests that reject paid plans, unsafe database settings, enabled billing, and HTTP hosting.
- Run frontend lint, TypeScript checks and a production build with free-demo UI enabled and the existing Azure API configured.
- Package source and standalone assets, excluding environment files and local user data. Retain ZIP artifacts for seven days.
- Authenticate with Azure OIDC, without storing a client password or publish profile in GitHub.
- Validate both existing apps use F1 and HTTPS, and backend safety settings match the isolated demo. The workflow cannot change the plan or create resources.
- Deploy `careeros-api-nobi` and the current `careeros-app` frontend sequentially, restarting each runtime to load the uploaded code. Verify exact package revisions, health/database, frontend proxy, public demo login and authenticated jobs read. A failed check marks the run failed.
- Serialize Azure releases so one deployment does not race another. Main builds use a separate queue so publishing both branches cannot cancel a pending release. F1 has no deployment slots: there may be downtime or a temporary mixed version while both apps restart. A failed release requires manual rollback; no database restore is automated.

This gates the limited demo's supported behavior, not the full product. Intentionally disabled features remain disabled.

## Access

Entra application `careeros-github-demo` trusts only `repo:Nobi004@148976917/Job_apply_agent@1345482141:environment:azure-demo`, the repository's actual ID-qualified OIDC subject. The GitHub environment permits only branch `codex/azure-free-demo`.

Its service principal has Website Contributor only on `careeros-api-nobi`,
`careeros-app`, and the legacy `careeros-demo-ui-nobi`, and Reader only on their existing F1 plan. The current frontend's scoped grant was explicitly approved on 2026-10-11. The retired
`careeros` app's assignment disappeared with deletion. Any new grant for a
future short frontend must receive explicit scoped approval. The replacement backend permission was
explicitly approved by the user. It has no subscription-wide role. GitHub
environment variables contain AZURE_CLIENT_ID, AZURE_TENANT_ID and
AZURE_SUBSCRIPTION_ID, which are identifiers, not credentials. Application
secrets remain in Azure app settings; CI does not synchronize or print them.

No paid Azure resource is created. GitHub-hosted runs on this private repository consume the account's included Actions allowance; availability depends on that allowance and account billing settings. F1 runtime quotas also continue to apply.

## Run and rollback

Push changes to the Azure branch, or use GitHub Actions → Azure free demo CI/CD → Run workflow and select that branch.

To rollback, dispatch the workflow on the Azure branch and enter a previous
**full 40-character commit SHA from that branch** in `release_sha`. It must be an
ancestor at or after `23b0331d30951246e144b66b8c37073072cc0257`, the tested migration
recovery baseline. The current workflow rebuilds the selected source against the
replacement backend, retests it, and verifies that exact earlier revision after
deployment. Deployment targets come from the current workflow checkout. This
changes code only; the isolated SQLite database and app secrets are preserved.

Release identity endpoints: `/demo/release` on the backend and `/demo-release.json` on the frontend. These expose only the non-secret Git commit SHA.

For local read-only verification: `python scripts/azure_demo_cicd.py --verify-only --release <sha>`.

## Verified deployment

The first complete successful run is [37975834703](https://github.com/Nobi004/Job_apply_agent/actions/runs/37975834703), deploying commit `9683a27d18fd105a60a5404d2a09deecc7d16591`. Both build and deploy jobs passed. All 23 targeted tests passed, alongside frontend lint, TypeScript and build checks. Azure recorded successful deployments for both apps; a separate local read-only smoke run verified the matching live revisions, database/API health, proxy, demo login and authenticated jobs read.

Earlier runs caught and blocked an artifact-upload configuration error and an OIDC subject mismatch before deployment. Both were corrected. Manual workflow dispatch was also accepted; its redundant queued run was cancelled to avoid deploying the same release twice.

Documentation-only commits with `[skip ci]` do not deploy; the release endpoints intentionally retain the last deployed code revision.

Backend migration release `8490b2bcd7c5c403deb8db8b1f52c9aa93da90d3` passed both
the [main build](https://github.com/Nobi004/Job_apply_agent/actions/runs/38082545571)
and [release build/deployment](https://github.com/Nobi004/Job_apply_agent/actions/runs/38082545315).
All 44 targeted checks passed. Both live manifests and independent smoke checks
matched that release after cutover. The workflow remains enabled and targets the
working long frontend until Azure accepts exact-name creation. The prepared legacy
redirect is not deployed. See the migration record for the remaining steps.
