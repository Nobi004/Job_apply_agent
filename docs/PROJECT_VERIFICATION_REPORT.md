# CareerOS — Feature Verification Report

**Tested:** 2026-12-11, against the live site `https://careeros-seven-eta.vercel.app`
**Method:** signed in with the judge demo account in a browser, visited each page, and called the main API endpoints from the signed-in session. Write actions changed data in the judge account only.
**Backend health:** `/health` returned `ok`, database connected, version 0.2.0.

## Summary

| Area | Status |
|---|---|
| Landing page, login page, route guard | Working |
| Judge demo sign-in | Working |
| Career Home, Jobs list, saved jobs | Working |
| Job search (on demand, 8 sources) | Working, but empty keywords give 0 results with no guidance |
| Job detail score breakdown | **Bug:** every category shows 0 |
| Resume upload and parsing | Working (API; plain text tested) |
| ATS scan | Working (API) |
| Applications (track) | Working (API) |
| Contacts (outreach) | Working (API) |
| Analytics page | Loads; no content detected in page text (needs visual check) |
| Profile, Settings, Search settings, Telegram, Admin login | Pages load |
| Session handling | **Issue:** no silent refresh; users return to login after about an hour |

## Public pages

| Check | Result |
|---|---|
| Landing page at `/` | Loads; sections, FAQ, free-plan text render |
| Login page | Google sign-in button and "Try the judge demo account" button both present |
| Route guard | Signed-out visit to `/career-home` redirects to `/login` |
| Staff sign-in page | Loads (`/admin/login`); not tested with staff credentials |

## Signed-in pages (judge demo account)

| Page | Result |
|---|---|
| Career Home (`/career-home`) | Loads. Shows metrics, application pipeline stages, search status, and action items |
| Jobs (`/jobs`) | Shows the 3 sample jobs with match scores. Save buttons present |
| Job detail (`/jobs/1`) | Loads with match score 85 and description. **Score breakdown shows 0 for all ten categories** |
| Saved jobs (`/saved-jobs`) | Loads. Saving via the API works and the saved job then appears on the list |
| Resumes (`/resumes`) | Loads with an empty library |
| Applications (`/applications`) | Loads with status filters |
| Analytics (`/analytics`) | Loads, but page text contained only the heading. Needs a visual check |
| Outreach (`/outreach`) | Loads with Contacts, Follow-ups, Interview Prep tabs |
| Profile (`/profile`) | Loads with About, Skills, Career sections |
| Search settings (`/search-settings`) | Loads with frequency, keywords, min score, and "Search Now" |
| Settings (`/settings`) | Loads with Policy, Notifications, and Application Policy sections |
| Telegram (`/telegram`) | Loads with "Not Connected" and a connect button. Connecting was not tested |

## API actions (called from the signed-in browser session)

| Action | Result |
|---|---|
| `GET /api/auth/me` | 200. Returns Judge Demo |
| `GET /api/jobs` | 200. 3 sample jobs |
| Save a job | 200. Saved job appears in saved jobs |
| `POST /api/search/now` with empty keywords | 200. Run completed, 0 jobs matched |
| Set keywords `python, fastapi, backend`, then search | 200. **10 jobs matched.** 7 of 8 sources succeeded |
| Create application (track) | 201. Status set by the server to `discovered` |
| Upload a text resume | 201. Parsed name and skills (Python, FastAPI, SQL, ...) |
| ATS scan of resume against a job description | 200. Overall score 64. Missing sections listed |
| Create contact | 201 |

## Issues found

1. **Job score breakdown shows zeros** on `/jobs/1`. The overall match score (85) and the per-category breakdown disagree. Likely the breakdown fields are not populated for sample jobs, or the frontend reads the wrong field. Fix before judging.
2. **Empty keywords give 0 results with no guidance.** A new user who clicks "Search Now" sees "0 jobs matched". Default the keywords from the profile, or show a prompt to add keywords first.
3. **No silent session refresh.** After about an hour, the next page load returns to login. The judge demo button signs back in, but a real user loses their place. Refresh the access token when a request returns 401.
4. **Analytics page content unclear.** The text extraction found only the title. Check it visually; if it is blank, it will look broken to judges.
5. **Shared demo password is in the public repo.** `src/api/free_demo.py` hardcodes the password for `demo@example.com`. Change it and move it to an environment variable.
6. **Deployment is on a feature branch.** The VPS backend runs `feat/judge-demo-login` at commit `5216d70`, not `main`. Merge the branch and redeploy from `main` so the next `main` deploy does not revert the demo endpoint.
7. **Test suite has 13 Windows-only failures.** All are in `tests/test_ai_core.py` and come from SQLite files still open during temp-folder cleanup (`WinError 32`). 1,376 tests pass. This is test cleanup, not application logic.
8. **Vercel to backend traffic is plain HTTP.** The guide accepts this for now. Passwords and tokens cross the internet unencrypted until a domain and TLS are added.

## Not tested

- Google sign-in (needs a real Google account)
- Telegram connection and digest delivery
- "Apply" button behavior (it may change application state; not clicked)
- Resume generation and cover letters (paid AI is disabled in the free setup)
- PDF and DOCX resume parsing (only plain text was uploaded)
- Admin dashboards (no staff credentials)
- Mobile layout, accessibility audit, and load testing
- Session expiry at the exact one-hour mark (inferred from the expired-token response)

## Data created during testing

The judge account now has: 1 saved job, 1 tracked application, 1 uploaded resume, 1 contact, 3 search runs, and search keywords set to `python, fastapi, backend`. Remove or reset these before judging if you want a clean demo.
