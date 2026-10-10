# Migration plan: careeros.azurewebsites.net

The user subsequently selected `careeros-app.azurewebsites.net`. See
[the replacement URL migration](CAREEROS_APP_MIGRATION.md) for current progress.
The exact-name conflict and completed backend cutover below remain historical
evidence; further attempts to reclaim `careeros` are no longer the active task.

Prepared 11 October 2026 (Asia/Dhaka). Execution started after the user's
instruction to perform the migration. Production traffic now uses the replacement
backend through the original frontend. The original backend was deleted after
successful cutover checks. Exact-name frontend creation is currently blocked by
Azure's naming service; the working original frontend remains the public site.

## Execution record

- Protected SQLite/file backup passed integrity and foreign-key checks. Its
  manifest contains 66 tables and two files; contents and credentials are excluded
  from Git and tool output.
- Replacement backend `careeros-api-nobi` was created on the existing F1 plan at
  `https://careeros-api-nobi-btamg4h3eegbb8cx.indiasouthcentral-01.azurewebsites.net`.
  Rehearsal restore matched table counts and file hashes. The current verified
  release passed API health, revision, public login and jobs checks there.
- The existing Google client now includes the new callback URI, saved with the
  user's explicit approval. The previous URI remains registered.
- A frontend recovery package targeting the replacement backend has been built.
  The production build passed; 44 isolated feature/deployment tests passed.
- CI target updates, runtime-role guards, a bounded Telegram migration option
  and the guarded PowerShell deployment wrapper are prepared locally.
- The user explicitly approved Website Contributor access for the existing CI
  identity only on the replacement backend; the assignment is verified.
- Telegram delivery was paused without dropping pending updates. With both
  backends stopped, the final snapshot was restored and checked. The replacement
  is now the sole writer; the original frontend uses it. Telegram's authenticated
  webhook points to the replacement backend and is verified.
- Fresh Google sign-in, account/profile reads, saved-job persistence and the
  fictional resume preview passed through the original frontend. Local ATS
  analysis completed and updated the fictional test resume's stored score.
- Intermediate cutover commit `8490b2bcd7c5c403deb8db8b1f52c9aa93da90d3` was
  pushed to both branches. Both [main build](https://github.com/Nobi004/Job_apply_agent/actions/runs/38082545571)
  and [release build/deployment](https://github.com/Nobi004/Job_apply_agent/actions/runs/38082545315)
  passed. Independent live smoke verification confirmed both revision manifests,
  health/database, API proxy, demo login and authenticated jobs.
- The stopped original backend was deleted after those acceptance gates passed.
  Azure's deleted-app inventory confirms the deletion. Both CLI creation and the
  documented management create API reject the exact frontend name with
  `Conflict: Website with given name careeros already exists` (extended code
  `54001`). Name availability also returns `AlreadyExists`. No additional app,
  resource group, hosting plan or paid resource was deleted or created to work
  around this conflict. No name-release time is confirmed.
- The active workflow still deploys `careeros-api-nobi` and
  `careeros-demo-ui-nobi`, and the backend retains the working long-origin Google
  callback. Do not switch either to `careeros` until actual provisioning succeeds.
  The new Google redirect remains registered in preparation.
- Short-origin sign-in, legacy redirect and final short-URL CI verification are
  pending actual name reclamation. `scripts/legacy_frontend_redirect.cjs` is
  prepared but is not deployed. Existing recovery artifacts and protected
  rehearsal/final backups remain outside Git; a fresh post-cutover backup is also
  retained. Local ATS testing changed only the fictional test resume's score to
  77; no real application or outgoing message was submitted.

## Resume after Azure accepts the exact name

1. Create only `careeros` on the existing F1 plan with Node 22, HTTPS and frontend
   settings. Require its returned hostname to be exactly `careeros.azurewebsites.net`.
   Do not restore or recreate the retired backend; the replacement is the sole writer.
2. Deploy the verified `8490b2b` frontend recovery package, built against the
   replacement API. Verify health, assets and proxy before changing OAuth settings.
3. Set the replacement's FRONTEND_URL and GOOGLE_REDIRECT_URI to the short origin,
   permit only the two known frontend CORS origins, and verify fresh Google login
   plus persisted account/resume/job data on the short origin.
4. Verify the existing scoped CI assignment for `careeros`; request explicit
   app-only permission if a new grant is needed. Change FRONTEND/UI in
   `scripts/azure_demo_cicd.py`, commit/push both branches, and require both builds
   and the release deployment to pass.
5. Only then deploy the prepared legacy redirect, using its file as `server.js`
   with the existing Node startup command. The redirect restarts old OAuth logins
   without forwarding authorization codes or state. Retain the tested recovery ZIP
   for restoring the long frontend if necessary. Remove obsolete CI app access
   after the redirect is verified, and update README/setup docs to the new live URL.

## Objective and verified starting state

Serve the existing CareerOS frontend at exactly
`https://careeros.azurewebsites.net`, preserving its dark navy/glass theme,
accounts, saved jobs, profiles, resumes and free-only feature restrictions.

| Role | Current app in careeros-free-demo | Current address |
| --- | --- | --- |
| Backend | careeros | https://careeros-e2f4hhbeh5feefem.indiasouthcentral-01.azurewebsites.net |
| Frontend | careeros-demo-ui-nobi | https://careeros-demo-ui-nobi.azurewebsites.net |

Both apps are running, require HTTPS and use existing F1 plan
`ASP-careerosfreedemo-bd87`. The Azure create operation rejected another app
named `careeros`, even though the name-availability endpoint returned true.
The availability response alone is therefore not an acceptance gate.

The backend uses `sqlite:////home/careeros-demo/demo.db`; resumes are stored in
`/home/careeros-demo/data/resumes`. Application deployment ZIPs exclude this
user data and secrets. Redeploying a ZIP alone cannot restore the database.

## Intended final state

| Role | Intended app | Address |
| --- | --- | --- |
| Backend | careeros-api-nobi (candidate; verify at execution) | Actual Azure hostname returned by creation |
| Primary frontend | careeros | https://careeros.azurewebsites.net |
| Recovery frontend | careeros-demo-ui-nobi | Keep the current URL available during validation |

All apps must use the existing F1 plan. Do not create paid plans, database
services, Blob Storage, DNS zones, custom domains, paid backups or paid AI.
Temporary coexistence is subject to the existing free quota; stop if capacity
is insufficient rather than upgrading. GitHub Actions usage remains subject
to the account's included allowance.

## Phase 1: prepare a recoverable backend migration

1. Record actual app resource IDs, runtime/start commands, HTTPS configuration,
   storage behavior, application-setting names, CI identity roles, Telegram
   webhook and deployed release. Export setting values only into protected
   local storage; never put credentials or user data in Git, Actions artifacts
   or tool output. Preserve JWT and encryption keys so migrated data remains
   readable and existing sessions on the current frontend can remain valid.
2. Check availability and create the replacement backend on the existing F1
   plan. Use the supported Python runtime and the current startup command.
   Confirm its real hostname instead of assuming a generated URL.
3. Take a consistent SQLite backup using SQLite's backup API, inventory and
   copy the entire persistent application-data directory, including resumes,
   and capture protected app configuration. Account for WAL/SHM files; do not
   copy only a live database file while writes continue. Hash the file manifest,
   run database integrity/foreign-key checks and record per-table counts.
4. Restore this rehearsal copy into the new backend. Deploy the current verified
   source artifact, keep background workers and billing disabled, and verify
   existing account/profile/job/resume records without publishing their contents.
   Check each database-referenced resume file is present and readable.
5. Prepare and test code changes for backend hostname, deployment resource names,
   frontend build-time BACKEND_URL and Telegram configuration. Retain a tested
   frontend package pointing at the old backend for rollback before cutover.
6. Prepare scoped CI access to the replacement backend. Keep OIDC constrained
   to the existing azure-demo environment/release branch, with Website Contributor
   only on the required app resources and Reader only on the F1 plan. Never grant
   subscription-wide access. Remove obsolete app assignments after cutover.

Acceptance gate: restored data matches the snapshot, authentication and API
checks pass, and the recovery artifacts/configuration are usable. The original
backend must still exist at this gate.

## Phase 2: move production traffic without freeing the name yet

1. Choose a brief maintenance window and pause automated deployments. Prevent
   all writes to the old backend, including OAuth callbacks and Telegram updates,
   not just browser POST requests. Pause Telegram delivery without dropping its
   queued updates. Take a final consistent database and resume snapshot.
2. Restore the final snapshot into the replacement backend and repeat integrity,
   counts and file checks. Do not permit writes to both databases: designate the
   replacement as the sole writer only after validation succeeds.
3. Rebuild/redeploy the existing frontend against the replacement backend, keeping
   the existing frontend URL and Google callback for this phase. Set the new
   backend's FRONTEND_URL/CORS_ORIGINS to the existing frontend initially.
4. Move the Telegram webhook to the replacement backend, retaining its secret
   validation and queued updates. The current configure_free_telegram.py refuses
   an existing different webhook: add an explicit migration option that permits
   replacement only when the current URL equals the recorded old URL. Keep the
   default refusal; do not introduce an unrestricted override. This change must
   be specifically authorized when the migration is executed.
5. Verify the current frontend with the replacement backend: Google sign-in,
   profile edits, saved jobs, on-demand search, resume upload/download/local
   analysis, interview preparation, application tracking and Telegram connection.
   Use a fictional test resume; do not send messages or submit real applications
   unless separately authorized. Successful checks must include persisted writes.
6. Confirm CI deploys the new backend and the existing frontend, and that live
   revision endpoints plus actual HTML/static assets match the release.
   Record this stable cutover release and preserve a new-backend recovery package.

Acceptance gate: the existing website works against the new backend, final data
is preserved, webhook routing is correct and the old backend is no longer used.
Only then is deletion of the original backend app a candidate action.

## Phase 3: free and claim the exact frontend name

This phase requires explicit authorization to delete the original backend app
and recreate its name as a frontend, after the preceding evidence is reviewable.
Planning approval is not deletion approval.

1. Verify a protected, tested backup exists and no live dependency uses the old
   backend. Obtain authorization for its deletion and the scoped CI target changes.
2. Delete only the original backend app `careeros`; retain the resource group,
   existing F1 plan, replacement backend, current frontend and protected backups.
   Deleting this app can remove its persistent /home data, so backups must already
   be restored and verified independently.
3. Create the new frontend app named `careeros` in the same tenant/subscription
   on the existing F1 plan, using the legacy default-hostname format via CLI/API.
   Do not opt into the generated hash/region hostname for this frontend. Require
   the returned defaultHostName to equal `careeros.azurewebsites.net` exactly.
4. If name reclamation, provisioning or DNS fails, stop this phase. Keep serving
   the old frontend against the new backend; do not delete additional resources.
   Azure naming/DNS timing is not guaranteed by the preliminary availability check.
5. Configure HTTPS and the Node startup/runtime, copy only frontend configuration,
   and deploy the tested frontend package pointing at the replacement backend.
   Do not copy database secrets into the frontend.
6. Before enabling Google sign-in on the new origin, register
   `https://careeros.azurewebsites.net/api/auth/google/callback` in the existing
   Google OAuth client. Retain the old callback temporarily. Add the new JavaScript
   origin if the client uses one. Keep state/nonce/PKCE and HttpOnly cookies intact.
7. Set backend FRONTEND_URL to `https://careeros.azurewebsites.net` and
   GOOGLE_REDIRECT_URI to that new callback. Allow only the current and new frontend
   origins during transition. OAuth must start and return on the same frontend
   hostname so the state cookie is available. Users sign in again on the new
   hostname; do not transfer sessions through URL query parameters or set a shared
   cookie for the azurewebsites.net public suffix.
8. Update the CI frontend target to the new `careeros` frontend and validate Python
   backend versus Node frontend roles before uploading either ZIP. Update
   scripts/azure_demo_cicd.py, scripts/configure_free_telegram.py, workflow build
   BACKEND_URL, tests and deployment documentation. Preserve isolated main/release
   queues, F1/HTTPS guards, restricted OIDC and secret exclusions.
9. Verify rollback artifacts are built with the new backend URL and supported
   migration-era settings. Do not assume an arbitrary pre-migration frontend
   commit can be redeployed unchanged: its build configuration may reference the
   retired backend. Document the minimum compatible rollback release.

## Final acceptance and recovery

Require both branch CI runs to pass and verify the public short URL, HTTPS,
correct source revision, logo/styles/assets, backend health/database, frontend
proxy, Google login and authenticated supported-feature checks. Verify resume
files and database counts after cutover. Confirm all remaining app plans are F1
and billing/paid services remain disabled. Check Telegram webhook health; actual
message delivery needs separate user authorization.

The recovery route remains the current long frontend URL, using a package built
for the replacement backend. Keep it working until the short URL and Google login
are verified. Then make it a redirect to the short URL, after documenting how to
restore the recovery package. Keep an old-callback transition window and clearly
handle in-progress logins that need to restart on the new hostname.

Before the backend cutover, restore the original frontend/backend pairing if
needed. After writes start on the new backend, recovery must use that current
database; reverting to the old snapshot would lose later changes. Before the
short URL is stable, recover through the long frontend with the new backend.
Once the name is repurposed, there is no instant switch back to the deleted old
backend app. Do not delete either surviving backend or recovery frontend during
this migration. Do not erase backups until the user approves their retention end.

## Limits and execution prerequisites

This is a migration, not a simple rename. A write-maintenance window and fresh
Google sign-in on the new origin are expected. Exact-name reclamation and DNS
propagation remain unverified until provisioning. The new backend name is only
a candidate. No zero-downtime or perfect-free-availability guarantee is made.

Execution needs access to Azure, the existing Google OAuth client, the existing
scoped GitHub identity and the existing Telegram bot configuration. Obtain explicit
approval for the reviewed destructive cutover before Phase 3; do not treat this
planning request as that approval.

Azure built-in App Service backups require a paid tier, so this plan uses manual
SQLite/file backups and the existing free hosting. Azure documents the legacy
and generated hostname formats and same-tenant name reservation, but its naming
service must still accept the actual create request.

References:
- [Azure default hostnames and name reservation](https://learn.microsoft.com/en-us/azure/app-service/reference-dangling-subdomain-prevention)
- [Azure App Service backup prerequisites](https://learn.microsoft.com/en-us/azure/app-service/manage-backup)
