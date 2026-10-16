# CareerOS — Architecture Diagram

> Repository-grounded architecture view. This document distinguishes the free Azure demo runtime from the broader source-code platform. It is not a claim that all source modules are enabled in production.

## 1. Deployed free-demo architecture

\`\`\`mermaid
flowchart TB
    User[Customer browser]
    Staff[Staff browser]

    subgraph Azure["Azure App Service deployment"]
      UI["Next.js frontend<br/>Career Home and workspace pages"]
      API["Python API<br/>src/api/free_demo.py"]
      StaffAPI["Separate staff API<br/>src/api/free_admin.py"]
      Guards["Free-mode guards<br/>FREE_DEMO=true<br/>BILLING_ENABLED=false"]
    end

    subgraph Auth["Identity and sessions"]
      Google["Google OAuth / OIDC"]
      CustomerSession["Customer session / JWT"]
      StaffSession["Separate staff session<br/>permission checks and step-up"]
    end

    subgraph Data["Free-demo persistence"]
      SQLite[("SQLite database")]
      ResumeFiles[("Local resume file storage")]
    end

    subgraph External["External services"]
      Remotive["Remotive public remote-job feed"]
      Telegram["Telegram Bot API<br/>optional"]
    end

    User --> UI
    Staff --> UI
    UI -->|Customer API requests| API
    UI -->|Staff API requests| StaffAPI
    UI <-->|Google sign-in redirect/callback| Google
    Google --> CustomerSession
    CustomerSession --> API
    StaffSession --> StaffAPI
    Guards -. restricts routes and paid operations .-> API
    Guards -. restricts staff capabilities .-> StaffAPI
    API <--> SQLite
    API <--> ResumeFiles
    API -->|On-demand job search| Remotive
    API -->|Optional digest / test message| Telegram
    StaffAPI <--> SQLite
    StaffAPI -->|Audited privileged operations| SQLite
\`\`\`

### Runtime boundaries

- The frontend is the user-facing Next.js application.
- The free API entry point explicitly registers a selected set of customer routes and applies free-demo restrictions.
- Customer and staff authentication are separate security boundaries; customer tokens do not authorize staff API access.
- SQLite and local resume storage are the free-demo persistence model. Do not substitute the full-platform PostgreSQL, Redis or object-storage architecture when describing this deployment.
- Remotive is used for the free deployment's on-demand job feed.
- Telegram is an optional external integration; delivery depends on bot configuration and Telegram availability.
- Billing, paid AI document generation, scheduled searches and automatic employer application submission are not enabled in the free deployment.

## 2. Customer request and data flow

\`\`\`mermaid
flowchart LR
    Browser["Next.js workspace"]
    Auth["Customer auth / route guards"]
    Profile["Profile and search settings"]
    Search["On-demand search and matching"]
    Jobs["Job feed / saved / ignored jobs"]
    Tracking["Application tracking"]
    Resume["Resume library and local analysis"]
    Networking["Contacts / follow-ups / interview prep"]
    Telegram["Telegram notification service"]
    DB[("SQLite")]
    Files[("Local resume files")]
    Feed["Remotive feed"]

    Browser --> Auth
    Auth --> Profile
    Auth --> Search
    Auth --> Jobs
    Auth --> Tracking
    Auth --> Resume
    Auth --> Networking
    Auth --> Telegram
    Profile <--> DB
    Search --> Feed
    Feed --> Search
    Search <--> DB
    Jobs <--> DB
    Tracking <--> DB
    Resume <--> DB
    Resume <--> Files
    Networking <--> DB
    Search -. optional digest when configured .-> Telegram
\`\`\`

Application tracking records progress in CareerOS. They do not represent a submission to an employer; the customer follows the job-source link to apply externally.

## 3. Separate staff/admin security boundary

\`\`\`mermaid
flowchart TB
    StaffUser["Authorized staff member"]
    AdminUI["Admin UI<br/>/admin/*"]
    Login["Staff credential verification<br/>rate limiting / optional MFA"]
    Session["Staff session"]
    RBAC["Role and permission checks"]
    StepUp["Fresh step-up authentication<br/>for sensitive actions"]
    AdminAPI["Free admin route allow-list"]
    Audit[("Audit records")]
    DB[("SQLite application data")]

    StaffUser --> AdminUI
    AdminUI --> Login
    Login -->|Valid| Session
    Session --> RBAC
    RBAC --> AdminAPI
    AdminAPI <--> DB
    AdminAPI --> Audit
    AdminAPI -->|Sensitive contact reveal| StepUp
    StepUp -->|Allowed| AdminAPI
    StepUp -->|Denied| Deny["Reject action / keep data masked"]
\`\`\`

The admin API is a separate authentication domain. Privileged actions must be authorized server-side; sensitive data access requires the applicable permission and fresh step-up, with audit recording.

## 4. Broader source platform versus free runtime

The repository contains broader modules and routes that must not be interpreted as enabled simply because source code exists.

| Capability | Free Azure runtime |
|---|---|
| Customer workspace and profile | Enabled for personal accounts |
| Public demo account | Read-only |
| On-demand Remotive search | Enabled |
| Save / ignore jobs | Enabled for personal accounts |
| Manual application tracking | Enabled |
| Resume upload and local analysis | Enabled within documented limits |
| Contacts, follow-up records and templates | Available through free feature routes |
| Optional Telegram bot integration | Configuration-dependent |
| Separate limited staff/admin API | Enabled with staff authorization |
| Billing and paid subscriptions | Disabled |
| Paid AI resume/cover-letter generation | Disabled |
| Automatic/scheduled job searching | Disabled |
| Automatic employer application submission | Disabled |
| Email/webhook delivery and continuous background workers | Not enabled in the free deployment |

## Source-of-truth files

- src/api/free_demo.py — free runtime composition and customer route allow-list.
- src/api/free_features.py — free customer workflows.
- src/api/free_admin.py — separate staff/admin free runtime.
- src/api/routes/auth.py and src/auth/oauth_google.py — customer auth/OAuth implementation.
- src/api/routes/profile.py, src/api/routes/search.py, src/api/routes/jobs.py, src/api/routes/applications.py, src/api/routes/resumes.py, src/api/routes/ats.py, src/api/routes/networking.py — feature APIs.
- frontend/src/lib/auth.tsx and frontend/src/app/(admin)/layout.tsx — frontend session/route boundaries.
- docs/deployment/FREE_FEATURE_VERIFICATION.md and docs/deployment/AZURE_FREE_DEMO.md — deployment boundaries and feature evidence.

## Change-control rule

Update this diagram only after reviewing frontend feature flags, backend route registration/runtime guards, persistence configuration, and deployment/release evidence. Keep source-only or planned capabilities outside the deployed architecture until they are actually enabled.
