# CareerOS feature audit — October 11, 2026

Target: https://careeros-demo-ui-nobi.azurewebsites.net
Deployed application revision: 05d8df89a7b92ef54f04ca20e149b67267d5c88d.

Verdict: the enabled personal workflows work in the exercised paths, but the entire website is not fully functional or perfect. All 12 main pages were visited. 32 existing automated checks and 3 additional isolated workflow checks passed. Independent live verification passed for both release manifests, health, database, frontend proxy, login and jobs.

| Feature | Fresh evidence | Status |
| --- | --- | --- |
| Google authentication | Fresh Google sign-in reached Career Home; logout returned to login. | Pass |
| Responsive navigation | Drawer opens, navigation closes it, all 12 destinations reached. | Pass at current browser width; other sizes not exhaustively tested |
| Career Home | Personal counts, persisted search history and local strategy load. | Pass |
| Jobs/detail | 11 accumulated personal jobs render, original Remotive URLs and descriptions present. | Pass with score/state display defects below |
| Saved jobs | Senior AI Engineer remains saved from yesterday. Existing save API checks pass. | Persistence pass; saved state not reflected consistently elsewhere |
| Profile | About, Skills, Career tabs load. Save unchanged profile completes. Isolated changed-field persistence and isolation pass. | Exercised paths pass |
| Search | Fresh public feed discovered 18 listings and returned 10 matches; history shows completed second run. | Pass; on demand only |
| Resume library | Existing approved fictional upload persists; local preview and ATS recheck return score 80. Fresh TXT/PDF/DOCX uploads and ownership checks pass in isolated tests. | Pass for supported files; no new live file upload in this audit |
| ATS scan | Fictional text returns score 79, sections and keyword results. | Pass; heuristic score |
| Skill gap | Python/SQL matched; Docker/Kubernetes missing with learning suggestions. | Pass |
| Interview prep | Fictional company/role produces questions, frameworks, topics, checklist and tips. | Pass; local templates |
| Outreach draft | Fictional contact produces a draft; nothing sent. | Functional draft with generic/awkward wording |
| Contacts/follow-ups | Live empty states load. Isolated contact creation/read/delete, follow-up persistence and ownership pass. | API pass; populated live UI not verified |
| Application tracking | Live empty state/filter render. Isolated creation, qualified transition, events and ownership pass. | API pass; populated live UI not verified |
| Analytics | Zero-application dashboard renders; endpoints pass isolated checks. | Empty state pass; populated analytics not verified |
| Settings | Policy and notification forms load; unchanged notification save completes. Changed preferences/policy persist separately per user in isolated tests. | Exercised paths pass |
| Telegram | API accessible, correct CareerOS webhook, zero pending updates, no recorded delivery error. Account reads Not Connected. | Configuration pass; actual connection/delivery unverified |
| CI/CD | Deployed revision verified independently; prior successful release is unchanged. | Live deployment checks pass; no new deployment triggered |

## Issues remaining

1. Visible controls imply unavailable capabilities: email/password registration and password recovery, email/webhook Send Test, generated application resumes/cover letters and automatic submission are omitted from the free backend. Isolated requests confirm 403. These controls should clearly explain unavailability or be hidden. They are not working features.
2. Jobs and saved-job cards display Role/Skills/Experience zero components alongside a neutral total of 70. Job detail explains the free estimate, but list cards remain misleading.
3. A job already present in Saved Jobs still shows Save in job detail and Save job in the ordinary Jobs list. Stored saved state survives; the other views do not reflect it consistently.
4. Search history updates immediately, while Last run text remains the previous timestamp until the page reloads. After signing back in, Career Home labels this newly completed search as 6h ago, indicating a UTC/local-time display mismatch. Displayed duration is 0.0 seconds and does not represent the whole public-feed fetch.
5. Outreach draft includes awkward duplicated wording and generic Applicant/company/role defaults. It needs human editing.
6. The older fictional resume's stored preview still contains its pre-fix phone/date extraction. Parser fixes apply to new parsing; old uploads are not automatically reparsed. Confirming this old preview would require review.
7. The notification bell opens Settings on the Policy tab rather than directly selecting Notifications.

## Limits and side effects

No real job application was submitted, no message/email was sent, no credential or paid resource was changed, and no real user records were deleted. One on-demand search was added; the fictional resume's ATS score was updated. Existing profile and notification values were saved without changing them. CRUD writes/deletes used an isolated in-memory test database, not the live account.

Telegram requires the user to open Connect via Telegram and press Start. Actual chat receipt, populated live application/contact/analytics screens, destructive actions, administrative features, OAuth failure branches, performance under load and every possible input are not verified. No audit can establish perfect reliability; free hosting quotas still apply.

Additional reproducible isolated checks are in the ignored .azure-deploy/test_extended_audit.py. This audit made no application-source or deployment changes.

Fresh screenshot: .azure-deploy/audit-2026-10-11-home.jpg. User left signed in on Career Home.
