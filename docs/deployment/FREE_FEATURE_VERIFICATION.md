# Free personal feature verification

Verified on the Google-authenticated CareerOS account during the October 10, 2026 audit.

| Feature | Evidence |
| --- | --- |
| Profile updates | Live Save Profile completed using existing values. Isolated API tests verify changed fields persist and accounts remain separate. |
| Job search | Live Remotive request returned 17 public listings and 10 matches; completed run appeared in search history. |
| Job saving | Saved Senior AI Engineer, then verified it appears in Saved Jobs. No application was submitted. |
| Resume upload | Approved fictional TXT uploaded as Fictional audit resume, parsed skills displayed, library ATS score returned. Standalone ATS scan also passed the final live retest with score 74 and detected skills/experience/education sections. The fixture remains in the library. |
| Skill-gap analysis | Live final retest displays matched Python/SQL and missing Docker/Kubernetes, with learning suggestions. Fixed response mapping and false R substring matches. |
| Interview preparation | Live fictional-company request displayed questions, frameworks, topics, checklist and tips. |
| Telegram | Authenticated webhook configuration succeeded in CI. Account was not connected; user must press Start and verify receipt in Telegram. Actual chat delivery is not yet verified. |

32 isolated backend/deployment checks passed. Frontend lint and TypeScript checks passed; hosted CI additionally builds the production bundle and verifies exact deployed revisions, F1 plans, billing disabled, health, login and jobs.

## Cost and practical limits

Existing Azure F1 hosting, included persistent disk and SQLite are used. No paid AI, Blob Storage, paid scraper, subscription upgrade or continuous worker is enabled. Unrelated Azure resources retain their own billing. Private GitHub Actions use the account's included minutes and quotas.

Search runs on demand using a public feed delayed by 24 hours and cached for six hours. Resume limits are 10 MB per file, 20 files/50 MB per user and 500 MB total; PDFs must contain text. Local parsing and scores are heuristics, and interview preparation uses templates. Review extracted fields before importing them. Free hosting can sleep or exhaust its daily CPU/storage quota; unlimited operation or perfect accuracy is not promised.

The public demo account remains read-only; Google-authenticated personal accounts can use the enabled workflows. Paid document-generation and automatic application-submission routes remain unavailable.

Final deployed release: `05d8df89a7b92ef54f04ca20e149b67267d5c88d`.

Successful workflow: https://github.com/Nobi004/Job_apply_agent/actions/runs/37980847952 . Independent release verification passed for backend, frontend, database, proxy, login and jobs.
