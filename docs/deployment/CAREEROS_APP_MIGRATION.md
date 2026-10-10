# Alternative short URL: careeros-app.azurewebsites.net

11 October 2026 (Asia/Dhaka). The user selected this address after Azure rejected
the exact `careeros` name. This replaces the exact-name reclamation objective in
SHORT_URL_MIGRATION_PLAN.md; the completed backend migration remains valid.

## Verified preparation

- Azure accepted app `careeros-app` with the exact legacy-format default hostname
  `careeros-app.azurewebsites.net` on existing Free F1 plan
  `ASP-careerosfreedemo-bd87`. HTTPS is enabled and basic publishing auth is disabled.
- The Node 22 standalone frontend uses only frontend settings; backend secrets
  and user data were not copied. Backend `careeros-api-nobi` remains the sole writer.
- The successfully verified cutover package `8490b2b` is deployed. Independent
  checks passed both release manifests, health/database, frontend API proxy,
  public sample login and authenticated jobs read through the new origin.
- All 44 isolated free-feature and deployment tests passed. The prepared legacy
  redirect passed Node syntax validation and targets the new `careeros-app` URL.
- With explicit user approval, Google saved
  `https://careeros-app.azurewebsites.net/api/auth/google/callback` as the sole
  authorized redirect URI. The two previous URLs were removed at the user's
  request. Reopening the client confirmed the stored list.
- The backend's FRONTEND_URL and GOOGLE_REDIRECT_URI now use the new origin.
  Restricted CORS permits the new and recovery origins. After a backend restart,
  both direct backend and new frontend OAuth requests emitted the exact new URI.
  The initial Google login attempt returned redirect_uri_mismatch while the
  saved change was propagating. A fresh retry subsequently succeeded, returned
  to the new frontend and opened the existing authenticated personal Career Home.

## Approvals pending

Website Contributor access for existing identity `careeros-github-demo` only on
the new frontend app is still awaiting its separate app-level approval. The
Google callback approval was received and applied; it does not authorize the
separate CI role. No CI assignment has been granted for this frontend yet.

The published CI frontend target still uses the long frontend. Local
deployment-target changes are prepared but
must not be pushed until the new app-only CI assignment is authorized and verified.
No legacy redirect has been deployed yet. Fresh Google login on the long frontend
no longer works with its old-origin state cookie. Use the new origin. Restoring
Google login on a recovery frontend requires reauthorizing and reconfiguring its
exact callback; restoring an old ZIP alone does not restore OAuth configuration.

## Finish after the requested approvals

1. Grant only the approved app-level Website Contributor role to the existing CI
   identity. Keep its OIDC trust and existing plan Reader permission restricted.
2. Publish the guarded frontend target changes to both branches. Require both
   build runs and the release deployment to pass, then independently verify their
   live revision manifests and supported authentication/API flows.
3. Redirect the old frontend only after acceptance. Preserve the verified recovery
   package; restart old-origin OAuth callbacks at the new login page without
   forwarding codes/state. Remove obsolete CI access to the recovery frontend
   only after its redirect is verified.
4. Update active deployment docs with final CI evidence and
   actual CI evidence. Keep protected backups and the original migration record.

No paid plan, paid database, storage service, DNS zone, domain purchase or paid AI
was introduced. F1 and account-level free quotas still apply.
