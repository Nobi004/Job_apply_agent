# CareerOS — Repository-Grounded User Flow

> Purpose: document the user journeys implemented by the repository without conflating source-code modules with features enabled in the free Azure deployment.

## Evidence boundary

- Repository: [Nobi004/Job_apply_agent](https://github.com/Nobi004/Job_apply_agent)
- Source branch inspected: \`codex/azure-free-demo\`; the inspected tree SHA was \`068b10897278cc6c4e9320c66cb00f68b83f6040\`. The \`main\` tree returned the same tree SHA during this inspection.
- Live entry point: [careeros-app.azurewebsites.net](https://careeros-app.azurewebsites.net/)
- Live-mode controls: frontend \`NEXT_PUBLIC_FREE_DEMO=true\`; backend \`FREE_DEMO=true\`; billing is disabled.
- Runtime registration is the boundary for live backend functionality: \`src/api/free_demo.py\` explicitly includes only selected routes and returns an unavailable response for other endpoints.
- The public shared demo account is read-only. Google-authenticated customer accounts are separate personal accounts.
- This document describes code paths and deployment configuration. It does not claim that every screen or every external integration was manually exercised during this review.

### Diagram legend

- Solid path: enabled or represented in the free-deployment route/UI configuration.
- Dashed path: source-code/full-platform capability that is not enabled in the free Azure deployment.
- A tracking record is **not** an employer application submission.

---

## 1. Customer entry and authentication

\`\`\`mermaid
flowchart TD
    Visitor[Visitor] --> Landing[Public landing page]
    Landing --> Login[Login page]
    Landing --> Signup[Signup page]

    Login --> Choice{Choose sign-in path}
    Choice -->|Google| GoogleStart[GET /auth/google/login]
    GoogleStart --> Google[Google OAuth / OIDC]
    Google --> Callback[GET /auth/google/callback]
    Callback --> Valid{State, PKCE, ID token<br/>and verified email valid?}
    Valid -->|No| AuthError[Authentication error]
    AuthError --> Login
    Valid -->|Yes| Existing{Existing customer account?}
    Existing -->|Yes| Link[Validate or link Google identity]
    Existing -->|No| Create[Create personal user,<br/>free subscription record and profile]
    Link --> Session[Issue customer session cookies]
    Create --> Session
    Session --> Home[Redirect to public home page]
    Home --> Workspace[Open My Workspace / Career Home]

    Choice -->|Public demo credentials| DemoLogin[POST /auth/login]
    DemoLogin --> DemoAccount[Shared fictional demo account]
    DemoAccount --> ReadOnly[Read-only browsing<br/>mutations are rejected]
    ReadOnly --> JobsDemo[View sample jobs and workspace UI]

    Signup --> GoogleSignup[Google sign-in is the supported<br/>personal-account creation path]
    Signup -.-> EmailSignup[Email/password registration<br/>not enabled in free deployment]
    Login -.-> Recovery[Email verification and<br/>password recovery flows unavailable<br/>in free deployment]

    Workspace --> Guard{Customer session valid?}
    Guard -->|No| Login
    Guard -->|Yes| Dashboard[Career Home]
\`\`\`

**Verified behavior**
- Google OAuth uses a state cookie and PKCE, validates the returned identity token, and requires a verified Google email for account creation/linking.
- A new Google customer receives a personal profile and free-plan subscription record.
- The public shared demo account is explicitly read-only; its mutation requests are rejected by the free-demo middleware.
- Staff authentication is separate and is not granted by a customer Google session.
- The dashboard layout redirects unauthenticated customers to the login page.
- In free mode, email/password registration, email verification, and email-based password recovery are not exposed by the free backend entry point. The shared demo login is not a writable personal workspace.

---

## 2. Main customer journey: profile → search → jobs → tracking

\`\`\`mermaid
flowchart TD
    Start[Authenticated personal account] --> CareerHome[Career Home overview]
    CareerHome --> Profile[Profile]
    CareerHome --> SearchSettings[Search settings]
    CareerHome --> Jobs[Jobs]
    CareerHome --> Saved[Saved Jobs]
    CareerHome --> Applications[Applications]
    CareerHome --> ResumeTools[Resume tools / Resume library]
    CareerHome --> Outreach[Outreach]
    CareerHome --> Telegram[Telegram]
    CareerHome --> Analytics[Analytics]
    CareerHome --> Settings[Settings]

    Profile --> ProfileData[Edit profile details,<br/>skills, experience and career preferences]
    ProfileData --> SearchSettings
    SearchSettings --> SearchNow[User clicks Search Now]
    SearchNow --> Feed[Fetch cached/refreshed Remotive feed]
    Feed --> Match[Local keyword and skill matching]
    Match --> Persist[Persist matching jobs and search-run metrics]
    Persist --> Jobs

    Jobs --> Detail[Job detail]
    Detail --> JobAction{Choose an action}
    JobAction -->|Save| Save[Save job]
    Save --> Saved
    Saved --> Unsave[Unsave when no longer needed]
    Unsave --> Saved
    JobAction -->|Ignore| Ignore[Ignore job for this user]
    Ignore --> Jobs
    JobAction -->|Open listing| Employer[Open original employer/job-source URL]
    Employer --> ApplyManually[User applies on the employer's website]
    JobAction -->|Track application| CreateTracking[Create an application tracking record]
    CreateTracking --> Applications
    ApplyManually --> Applications

    Applications --> AppDetail[Application detail]
    AppDetail --> ManualStatus[Manually update tracking status]
    ManualStatus --> Analytics
    Analytics --> CareerHome

    SearchNow -.-> AutoSchedule[Automatic/continuous search scheduling<br/>disabled in free Azure deployment]
    Detail -.-> AutoSubmit[Automatic employer application submission<br/>disabled in free Azure deployment]
\`\`\`

### What the flow means

1. **Profile is user-managed, not a forced onboarding wizard.** Users can edit profile details, skills, experience and career preferences at any time.
2. **Search is on demand.** In the free deployment, search uses the Remotive public remote-job feed. The feed may be delayed by 24 hours and is cached for up to six hours. Matching is performed locally from profile/search terms and skills.
3. **Search settings are partly constrained in free mode.** The UI disables automatic schedule/frequency controls. The user initiates a run with **Search Now**.
4. **Job actions are personal state changes.** Users can save, unsave and ignore jobs; these states are scoped to the authenticated user.
5. **Tracking is not applying.** “Track application” creates a progress record in CareerOS. The user must open the original listing and submit their application directly to the employer. CareerOS does not submit the application in the free deployment.
6. **Analytics are based on recorded progress.** The workspace and Analytics page show personal dashboard, lifecycle/funnel and outcome information based on available records.

---

## 3. Resume library and free resume analysis

\`\`\`mermaid
flowchart TD
    ResumeEntry[Resume Library or Resume Tools] --> Source{Choose resume input}
    Source -->|Upload| Upload[Upload PDF, DOCX or TXT<br/>maximum 10 MB per file]
    Source -->|Library| Select[Select a saved resume]
    Source -->|Paste| Paste[Paste resume text]

    Upload --> Extract[Extract text and parse locally]
    Extract --> Stored[Store file and parsed fields<br/>in the personal resume library]
    Stored --> Review[Review resume details]
    Review --> Confirm[Confirm selected extracted fields<br/>when importing to profile]
    Review --> LibraryActions[Set primary resume or delete]
    Select --> LoadText[Load extracted resume text]
    LoadText --> Analyze
    Paste --> Analyze
    Confirm --> Analyze
    Analyze[Run local resume analysis] --> Type{Analysis type}
    Type -->|ATS scan| ATS[Keyword match, score<br/>and content feedback]
    Type -->|Skill gap| Gap[Compare candidate skills<br/>with job description]
    ATS --> Results[Review results and suggestions]
    Gap --> Results
    Results --> Edit[Edit resume text or profile yourself]
    Edit --> Analyze

    Stored -.-> PaidGeneration[AI-generated tailored resume/cover letter<br/>disabled in free deployment]
\`\`\`

**Free-mode constraints**
- Resume upload and parsing use local extraction/parsing, not a paid document-AI service.
- The free deployment documents limits of 10 MB per file, 20 files / 50 MB per user, and 500 MB total storage. PDFs must contain extractable text.
- ATS scores and skill-gap feedback are heuristic/local analysis; they are not a guarantee of ATS performance or interview success.
- Paid AI resume/cover-letter generation and document-generation endpoints are not enabled by the free backend entry point.
- The resume library supports listing, viewing text/details, setting a primary resume, deleting a resume and confirming extracted fields.

---

## 4. Networking, interview preparation and follow-ups

\`\`\`mermaid
flowchart TD
    Outreach[Outreach workspace] --> Tab{Choose tab}
    Tab --> Contacts[Contacts]
    Contacts --> AddContact[Add contact details]
    Contacts --> RemoveContact[Delete a saved contact]

    Tab --> Followups[Follow-ups]
    Followups --> NeedContact{Saved contact exists?}
    NeedContact -->|No| AddContact
    NeedContact -->|Yes| Schedule[Create a follow-up record<br/>with company, role, priority and notes]
    Schedule --> FollowupList[Review saved follow-up records]

    Tab --> Interview[Interview Prep]
    Interview --> CompanyRole[Enter company and role]
    CompanyRole --> PrepKit[Generate template-based prep kit]
    PrepKit --> Questions[Review question frameworks,<br/>technical topics and checklist]

    Tab --> Message[Outreach message generator]
    Message --> ContactName[Enter target/contact name]
    ContactName --> Template[Generate a template-based message]
    Template --> ReviewMessage[Review and copy/edit the message]
\`\`\`

The free code path includes personal contacts, follow-up records, template-based interview preparation and template-based outreach messages. A follow-up record is a tracker; this diagram does **not** imply that CareerOS automatically sends the follow-up message.

---

## 5. Optional Telegram connection and notifications

\`\`\`mermaid
flowchart TD
    TelegramPage[Telegram page] --> Status[Check connection status]
    Status --> Connected{Already connected?}
    Connected -->|No| DeepLink[Request Telegram deep link]
    DeepLink --> OpenBot[Open Telegram bot]
    OpenBot --> StartBot[User presses Start within 15 minutes]
    StartBot --> Webhook[Authenticated Telegram webhook links chat to user]
    Webhook --> Refresh[Refresh status in CareerOS]
    Refresh --> Connected
    Connected -->|Yes| Actions{Choose action}
    Actions --> Test[Send test message]
    Actions --> Digest[Send digest now]
    Actions --> Preferences[Toggle notifications/digest settings]
    Actions --> Disconnect[Disconnect Telegram]

    SearchRun[User runs Search Now] --> AutoDigest{Connected and both<br/>notification/digest flags enabled?}
    AutoDigest -->|Yes| SendDigest[Attempt a job digest]
    AutoDigest -->|No| Dashboard[Results remain in CareerOS]
    SendDigest --> Delivery{Telegram delivery succeeds?}
    Delivery -->|Yes| Dashboard
    Delivery -->|No| Retry[Show failure; user can retry<br/>from the Telegram page]
\`\`\`

- Telegram is optional.
- Manual **Send Digest** requires a connected account and available jobs from a search or saved jobs.
- A search can attempt an automatic digest when the account is connected and the relevant settings are enabled.
- Delivery depends on the bot configuration and Telegram availability; a successful UI action should not be assumed unless the app reports success.
- Continuous scheduled searches and a continuously running worker are not enabled in the free Azure deployment.

---

## 6. Settings and logout

\`\`\`mermaid
flowchart TD
    Settings[Settings] --> Policy[Application policy settings]
    Settings --> NotificationPrefs[Notification preferences]
    NotificationPrefs --> Telegram[Use Telegram page for free notifications]
    NotificationPrefs -.-> EmailWebhook[Email/webhook delivery unavailable<br/>in free Azure deployment]
    Settings -.-> Billing[Billing/subscription UI and endpoints<br/>disabled in free Azure deployment]

    AnyPage[Authenticated customer page] --> Logout[Click Log out]
    Logout --> Revoke[POST /auth/logout and clear client tokens]
    Revoke --> Login[Redirect to /login]
\`\`\`

The free UI exposes policy and notification-preference areas. Email/webhook test delivery is disabled. Billing is hidden by the live feature flag and billing is disabled in the free backend.

---

## 7. Separate staff/admin journey

\`\`\`mermaid
flowchart TD
    Staff[Staff member] --> AdminLogin[/admin/login]
    AdminLogin --> Credentials[Submit staff email/password<br/>and MFA code when required]
    Credentials --> StaffAuth{Credentials valid<br/>and rate limit not exceeded?}
    StaffAuth -->|No| LoginError[Show login error / retry later]
    LoginError --> AdminLogin
    StaffAuth -->|Yes| Token[Issue separate staff session token]
    Token --> Users[/admin/users]
    Users --> UserList[Browse users]
    UserList --> User360[/admin/users/:id]
    User360 --> Summary[Summary: account state,<br/>application count and recent runs]
    User360 --> Access[Effective feature access]
    User360 --> Usage[Usage ledger/balance]
    User360 --> Support[Open support case]
    Summary --> Run[/admin/runs/:id]
    Support --> Cases[/admin/cases]
    User360 --> Reveal[Reveal contact email]
    Reveal --> StepUp{Fresh step-up and<br/>permission required}
    StepUp -->|Denied| Masked[Keep email masked]
    StepUp -->|Allowed| Revealed[Reveal permitted field<br/>and audit the action]

    Users --> Dashboards[/admin/dashboards]
    Users --> Audit[/admin/audit]
    Usage --> Compensation[Request usage compensation<br/>through case/command controls]
    Compensation --> Controls[Permission, command policy and<br/>audit controls apply]

    AdminPages[Any protected admin page] --> TokenCheck{Valid staff session?}
    TokenCheck -->|No| AdminLogin
    TokenCheck -->|Yes| AdminPages
    AdminPages --> StepUpHeader[Optional fresh step-up in admin header]
    AdminPages --> AdminLogout[Log out]
    AdminLogout --> Revoke[Revoke staff session]
    Revoke --> AdminLogin
\`\`\`

**Admin boundary**
- Staff login is separate from customer login; a customer Google session or public demo session cannot authenticate to staff APIs.
- The admin layout redirects to staff login when no staff token is present.
- The free admin API explicitly registers a subset of the full admin API: user list/overview/access/usage, search-run inspection, application trace, audit events, support cases, limited command/compensation controls, metrics and founder/operations dashboards.
- Staff permissions are enforced by the backend. Revealing contact information requires a fresh step-up and the relevant permission; the action is audited.
- Staff sessions are documented as expiring after eight hours or fifteen minutes of inactivity; logout revokes the stored session.
- Export jobs, scheduled reports, privacy deletion and broad platform controls are not enabled in the free admin entry point. The diagram does not imply that every admin screen/action has been manually tested against the live staff account.

---

## 8. Full-platform source features that must not be presented as live free features

These modules/routes exist in the broader source code or documentation, but the free Azure entry point does not enable the corresponding workflow:

\`\`\`mermaid
flowchart LR
    FullPlatform[Broader source-code modules] -.-> MultiSource[Multi-source job aggregation<br/>and advanced ranking]
    FullPlatform -.-> Scheduler[Automatic/daily search scheduler]
    FullPlatform -.-> PaidDocs[Paid AI resume/cover-letter generation]
    FullPlatform -.-> AutoApply[Automated employer application submission]
    FullPlatform -.-> Billing[Paid subscription/billing workflow]
    FullPlatform -.-> Email[Email/webhook notification delivery]
    FullPlatform -.-> Background[Continuous background workers<br/>and scheduled delivery]
\`\`\`

Do not infer that a feature is available merely because its page, client function, API route or test exists in the repository. The free backend entry point is an explicit allow-list of routes; other endpoints return an unavailable response. In particular:

- The live search source is Remotive, not all sources listed in the broader architecture.
- Search runs are user-triggered; the scheduler controls are disabled.
- Application records are for manual progress tracking; employer submission is not automated.
- Paid AI document generation and billing are disabled.
- The live free account uses SQLite and local persistent resume storage rather than the full-platform PostgreSQL/Redis/object-storage topology.

---

## Source files used to ground this map

- Landing and authentication UI: [frontend/src/app/page.tsx](../frontend/src/app/page.tsx), [login](../frontend/src/app/(auth)/login/page.tsx), [signup](../frontend/src/app/(auth)/signup/page.tsx), [auth provider](../frontend/src/lib/auth.tsx)
- Authentication/OIDC implementation: [src/api/routes/auth.py](../src/api/routes/auth.py), [src/auth/oauth_google.py](../src/auth/oauth_google.py)
- Free-mode route allow-list and read-only demo enforcement: [src/api/free_demo.py](../src/api/free_demo.py), [src/api/free_features.py](../src/api/free_features.py), [tests/test_free_demo.py](../tests/test_free_demo.py)
- Profile, jobs, search, application tracking: [profile routes](../src/api/routes/profile.py), [job routes](../src/api/routes/jobs.py), [search routes](../src/api/routes/search.py), [application routes](../src/api/routes/applications.py), [tracking routes](../src/api/routes/tracking.py)
- Resume and networking tools: [resume routes](../src/api/routes/resumes.py), [ATS routes](../src/api/routes/ats.py), [networking routes](../src/api/routes/networking.py)
- Dashboard/analytics/Telegram: [dashboard routes](../src/api/routes/dashboard.py), [free features](../src/api/free_features.py), [frontend Telegram page](../frontend/src/app/(dashboard)/telegram/page.tsx)
- Staff/admin separation and route allow-list: [src/api/free_admin.py](../src/api/free_admin.py), [full admin routes](../src/api/routes/admin/__init__.py), [admin layout](../frontend/src/app/(admin)/layout.tsx)
- Deployment boundaries: [project context](./PROJECT_CONTEXT.md), [free feature verification](./deployment/FREE_FEATURE_VERIFICATION.md), [Azure free demo configuration](./deployment/AZURE_FREE_DEMO.md), [README](../README.md)

## Maintenance rule

When the deployed feature set changes, update this document only after checking all three layers: (1) frontend page/feature flags, (2) backend route registration and runtime guards, and (3) current deployment/release evidence. Keep source-only or planned capabilities in the disabled section until the live deployment actually enables them.
