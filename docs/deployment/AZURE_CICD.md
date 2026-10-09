# Azure demo CI/CD

Workflow: `.github/workflows/deploy-azure-demo.yml`.

The deployment source branch is **`codex/azure-free-demo`**. Remote `main` contains a substantially different application from the Azure version, so it was not overwritten or merged. Changes to the Azure app must be committed and pushed to the Azure branch. Pull requests targeting that branch build and test without Azure access. Pushes deploy only after all workflow build gates pass.

## Gates and deployment

- Run isolated demo tests and tests that reject paid plans, unsafe database settings, enabled billing, and HTTP hosting.
- Run frontend lint, TypeScript checks and a production build with free-demo UI enabled and the existing Azure API configured.
- Package source and standalone assets, excluding environment files and local user data. Retain ZIP artifacts for seven days.
- Authenticate with Azure OIDC, without storing a client password or publish profile in GitHub.
- Validate both existing apps use F1 and HTTPS, and backend safety settings match the isolated demo. The workflow cannot change the plan or create resources.
- Deploy backend and frontend sequentially. Verify exact package revisions, health/database, frontend proxy, public demo login and authenticated jobs read. A failed check marks the run failed.
- Serialize releases so one deployment does not race another. F1 has no deployment slots: there may be downtime or a temporary mixed version while both apps restart. A failed release requires manual rollback; no database restore is automated.

This gates the limited demo's supported behavior, not the full product. Intentionally disabled features remain disabled.

## Access

Entra application `careeros-github-demo` trusts only `repo:Nobi004/Job_apply_agent:environment:azure-demo`. The GitHub environment permits only branch `codex/azure-free-demo`.

Its service principal has Website Contributor on `careeros` and `careeros-demo-ui-nobi`, and Reader on their existing F1 plan. It has no subscription-wide role. GitHub environment variables contain AZURE_CLIENT_ID, AZURE_TENANT_ID and AZURE_SUBSCRIPTION_ID, which are identifiers, not credentials. Application secrets remain in Azure app settings; CI does not synchronize or print them.

No paid Azure resource is created. GitHub-hosted runs on this private repository consume the account's included Actions allowance; availability depends on that allowance and account billing settings. F1 runtime quotas also continue to apply.

## Run and rollback

Push changes to the Azure branch, or use GitHub Actions → Azure free demo CI/CD → Run workflow and select that branch.

To rollback, dispatch the workflow on the Azure branch and enter a previous **full 40-character commit SHA from that branch** in `release_sha`. It must be an ancestor and contain the demo packaging code. CI rebuilds it, retests it, and verifies that exact earlier revision after deployment. This changes code only; the isolated SQLite database and app secrets are preserved.

Release identity endpoints: `/demo/release` on the backend and `/demo-release.json` on the frontend. These expose only the non-secret Git commit SHA.

For local read-only verification: `python scripts/azure_demo_cicd.py --verify-only --release <sha>`.
