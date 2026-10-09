# CareerOS manual browser audit — 2026-10-10

Target: https://careeros-demo-ui-nobi.azurewebsites.net

Audited in the user's signed-in Google account. All 12 main navigation pages were opened. Controls were tested where they could be exercised without sending messages, applying for jobs, uploading personal files, changing credentials, or modifying account preferences. This is a smoke audit, not proof that every branch works. No fixes or deployment changes were made during this audit.

## Results

| Area | Manual observation | Result |
| --- | --- | --- |
| Authentication | Existing Google session shows the correct personal name/email and survives navigation. | Working session; fresh sign-in/logout not repeated. |
| Career Home | Statistics and pipeline render. Strategy remains `Loading strategy...`. Personal account sees 3 fictional jobs and average score 80. | Partial; strategy unavailable and demo metrics are not personal career results. |
| Jobs | Three fictional listings and job detail render. Scores 75–85 have zero component scores. Save job returns the read-only demo error. Original listing URLs point to example.com. | Sample browsing works; saving/live discovery unavailable. |
| Saved Jobs | Empty list renders; saving a job cannot succeed. | Not validated as a functional saved-job workflow. |
| Applications | Empty list and status controls render; Interview filter can be selected. | Empty-state UI only; submission and lifecycle not tested. |
| Profile | Personal identity, About/Skills/Career tabs and fields render. Saving unchanged profile returns the demo error. | Viewing works; persistence blocked. |
| Search | Settings and defaults render. Search Now returns the demo error. | Live search unavailable; save settings not exercised. |
| Telegram | Not Connected renders. Connect via Telegram returns `This feature is disabled in the free demo.` | Connection and delivery unavailable; no messages sent. |
| Resume Tools | ATS Scan and Skill Gap forms accept fictional text and enable their buttons. Both requests return the read-only demo error. | Analysis unavailable. |
| Resume Library | Upload controls render alongside `This feature is disabled in the free demo.` and an empty library. | Unavailable; no file uploaded. |
| Outreach | Contacts, Follow-ups and Interview Prep tabs render. Lists are empty. Generate Prep Kit with fictional company/role returns the demo error. | Generation blocked; contact/follow-up persistence and message generation not individually submitted. |
| Analytics | Zero totals and no funnel/status/feedback data render. | Empty-state rendering only; populated analytics not verified. |
| Settings | Policy fields render. Notifications remains `Loading preferences...`. Clicking header bell produces no visible panel. No Billing tab is shown. | Notification preferences fail; bell has no observed response; policy save not exercised. |

## Defects and deployment limitations

1. **High: the full workflow is unavailable.** The free-demo backend deliberately blocks mutations and omits many feature routes. Visible actionable controls should explain this before submission rather than fail afterward.
2. **High: misleading fallback states.** Code inspection after the browser audit confirms omitted feature routes return HTTP 403; several frontend catch paths suppress errors and present empty/default results. Empty lists are not evidence that the underlying feature works.
3. **Medium: persistent loading states.** Career strategy and notification preferences never resolve to a useful result or an explicit unavailable message.
4. **Medium: narrow-viewport navigation obstructs content.** At the original approximately 848-pixel width, the sidebar covered controls; one earlier profile-tab attempt hit navigation instead. At a temporary 1280-pixel width, profile tabs worked. The original viewport was restored afterward.
5. **Medium: fictional scoring is internally inconsistent.** Total match scores render while component scores are zero. Demo totals should be clearly distinguished from personal results.
6. **Low: header notification bell has no observed visible response.** A click did not open a panel or navigate.

## Evidence and limits

Screenshots saved locally in `.azure-deploy/audit-notifications.jpg` (persistent preference loading) and `.azure-deploy/audit-home.jpg` (original-width sidebar overlap). These files are ignored by Git.

Read-only observations and blocked test submissions caused no successful account-data changes. The user remains signed in on Career Home. Actual job submissions, Telegram delivery, uploads/downloads, populated application analytics, logout, password recovery, and all destructive/security/billing actions were not exercised. No paid resources or services were enabled.

Conclusion: Google session, navigation, profile viewing and fictional job browsing work. This deployment is suitable for browsing a limited demo, not for using the complete CareerOS workflow.
