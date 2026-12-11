# Azure Free F1 demo

Current frontend: https://careeros-app.azurewebsites.net (Node).
Backend: `careeros-api-nobi` at
https://careeros-api-nobi-btamg4h3eegbb8cx.indiasouthcentral-01.azurewebsites.net.
The former backend was retired only after its database/files were restored and
the replacement deployment passed CI. Azure rejected recreating its exact name;
the user selected `careeros-app`, which was provisioned on the same F1 plan.
See CAREEROS_APP_MIGRATION.md for current progress.

This deployment provides free personal features for Google-authenticated users:
profile updates, saved jobs, on-demand Remotive job search, resume uploads,
local ATS/skill analysis, template-based interview preparation and Telegram.
The public sample account remains read-only. Paid AI providers, paid scrapers,
external storage, billing, automatic application submission and continuous
background scheduling are not registered in this app.

The backend runs `src.api.free_demo:app` on the existing Linux Free F1 plan.
It creates a dedicated SQLite database at `/home/careeros-demo/demo.db`.
The frontend runs the built Next.js standalone server on the same Free F1 plan.
No existing PostgreSQL database or user data is used.

Demo credentials are kept outside the repo; set `FREE_DEMO_PASSWORD` for the deployment (see the judge credentials file, not committed).
These credentials are public and the data is fictional. Use Google sign-in for your own separate account.

Staff administration is available at `/admin/login` with separately provisioned
staff email/password credentials. Google customer sessions and the shared demo
account cannot authenticate to staff APIs. Owner enrollment requires server
access; credentials are never committed. Staff sessions expire after eight hours
or fifteen minutes of inactivity; logout revokes the stored session. Sensitive
contact reveals require fresh password/MFA step-up authentication.

`src.api.free_admin` explicitly registers database-backed user views, support
cases, usage corrections, dashboards, audit and staff authentication at
`/admin/v1`, matching the frontend's `/api` rewrite. It rate-limits staff login
and recovery attempts. Export jobs, scheduled reports, privacy deletion and
platform controls remain unavailable in this free entrypoint. No new hosting,
external service or billing is enabled for the admin panel.

Backend app settings:

- `FREE_DEMO=true`
- `ENVIRONMENT=production` (secure authentication cookies)
- `DATABASE_URL=sqlite:////home/careeros-demo/demo.db`
- `JWT_SECRET_KEY`: fresh random deployment secret; never committed
- `SCM_DO_BUILD_DURING_DEPLOYMENT=true`
- `SMTP_USER=` and `SMTP_PASSWORD=` (no outgoing email)
- `BILLING_ENABLED=false`

Startup: `python -m uvicorn src.api.free_demo:app --host 0.0.0.0 --port 8000 --workers 1 --proxy-headers`.
Backend deployment uses `requirements-demo.txt` packaged as `requirements.txt`.

Build frontend with `NEXT_PUBLIC_FREE_DEMO=true` and `BACKEND_URL` set to the
Azure backend HTTPS origin. The API rewrite is compiled into the build.
Package with `python scripts/package_azure_demo.py`; ZIPs are saved in the ignored
`.azure-deploy` directory. The packaging script excludes local secrets and user data.

Frontend app settings: `SCM_DO_BUILD_DURING_DEPLOYMENT=false`,
`NODE_ENV=production`, `HOSTNAME=0.0.0.0`.
Frontend startup: `node server.js`.

Google OAuth settings use the credentials stored on the backend and
`GOOGLE_REDIRECT_URI=https://careeros-app.azurewebsites.net/api/auth/google/callback`.
Register that exact URI on the corresponding Google OAuth client. Google users
receive separate accounts; they never share the fictional demo account.
Only the `careeros-app` callback remains authorized in the Google client. The
user requested removal of both previous URLs. FRONTEND_URL uses the same new
origin. OAuth starts and returns on that hostname to validate its state cookie.

F1 has a 60 CPU-minute daily limit and shared storage/resource limits. Apps may
sleep or stop when quota is exhausted. Trial subscriptions can be suspended when
their trial expires; this demo does not promise indefinite availability.
Do not upgrade the plan or attach paid services to maintain the zero-cost scope.
Existing resources outside this demo retain their own billing and lifecycle.

Resumes use persistent `/home/careeros-demo/data/resumes`, included in the existing
F1 storage. Limits: 10 MB per file, 20 files and 50 MB per account, and 500 MB total
resume storage. Exceeding a limit rejects uploads instead of allocating paid storage.
Supported files: text-based PDF, DOCX and UTF-8 TXT. Image-only PDFs need external OCR
and are rejected when no text can be extracted. Processing is local, with no AI API.

Remotive attribution and original listing links are preserved. Its public feed is
delayed 24 hours and cached globally for six hours. Search runs on demand; it does
not run a paid scraper or a permanent worker. A temporarily unavailable source can
use a cached feed; otherwise it returns an explicit error.

Telegram uses the existing bot token. Run `scripts/configure_free_telegram.py`
after deployment to register its authenticated webhook. The script refuses to
replace a different existing webhook. Connection links are random, single-use,
and expire after 15 minutes. Users must open Telegram and press Start themselves.
Test/digest delivery is user-triggered, without paid broadcasting.

The one-time migration flag `--migrate-from` accepts only the recorded retired
backend URL. Routine CI runs use no migration flag and refuse any unrelated
webhook. Pending Telegram updates are preserved during migration.

Validation: run `tests/test_free_demo.py`, `tests/test_free_personal_features.py`
and `tests/test_azure_demo_deployment.py`; verify personal persistence, local
analysis, uploads, source availability and actual Telegram connection separately.
