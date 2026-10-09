# Azure Free F1 demo

This deployment is an isolated, read-only demonstration with fictional data.
It does not provide live job discovery, AI generation, account registration,
uploads, Telegram, or background scheduling. Google OAuth is enabled; its callback
must be authorized in Google Cloud before it can complete sign-in.

The backend runs `src.api.free_demo:app` on the existing Linux Free F1 plan.
It creates a dedicated SQLite database at `/home/careeros-demo/demo.db`.
The frontend runs the built Next.js standalone server on the same Free F1 plan.
No existing PostgreSQL database or user data is used.

Demo credentials: `demo@example.com` / `CareerOS-Demo-2026!`.
These credentials are public and the data is fictional. Do not enter personal data.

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
`GOOGLE_REDIRECT_URI=https://careeros-demo-ui-nobi.azurewebsites.net/api/auth/google/callback`.
Register that exact URI on the corresponding Google OAuth client. Google users
receive separate accounts; they never share the fictional demo account.

F1 has a 60 CPU-minute daily limit and shared storage/resource limits. Apps may
sleep or stop when quota is exhausted. Trial subscriptions can be suspended when
their trial expires; this demo does not promise indefinite availability.
Do not upgrade the plan or attach paid services to maintain the zero-cost scope.
Existing resources outside this demo retain their own billing and lifecycle.

Validation: run `tests/test_free_demo.py`, verify `/health`, sign in through the
frontend, inspect fictional `/jobs`, and verify `/search/now` returns HTTP 403.
