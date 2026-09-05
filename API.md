# CareerOS API Documentation

**Version:** 8.0.0
**Base URL:** `http://localhost:8000`
**Interactive Docs:** `http://localhost:8000/docs` (Swagger UI) | `http://localhost:8000/redoc` (ReDoc)

---

## Table of Contents

- [Authentication](#authentication)
- [Rate Limiting & Security](#rate-limiting--security)
- [Error Handling](#error-handling)
- [Endpoints](#endpoints)
  - [Health & Info](#1-health--info)
  - [Authentication](#2-authentication)
  - [Billing](#3-billing)
  - [ATS Scanning](#4-ats-scanning)
  - [Jobs](#5-jobs)
  - [Applications](#6-applications)
  - [Career Intelligence](#7-career-intelligence)
  - [Dashboard](#8-dashboard)
  - [Market Intelligence](#9-market-intelligence)
  - [Outreach](#10-outreach)
  - [Orchestration](#11-orchestration)
  - [Networking](#12-networking)
  - [Notifications](#13-notifications)
  - [Policy](#14-policy)
  - [Tracking](#15-tracking)
  - [Feedback & Calibration](#16-feedback--calibration)
- [Schemas Reference](#schemas-reference)
- [Environment Variables](#environment-variables)

---

## Authentication

CareerOS uses **JWT Bearer Tokens** for authentication.

### Obtaining a Token

**Register:**

```http
POST /auth/register
Content-Type: application/json

{
  "email": "user@example.com",
  "username": "johndoe",
  "password": "securepass123",
  "full_name": "John Doe"
}
```

**Response (201):**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "email": "user@example.com",
    "username": "johndoe",
    "full_name": "John Doe",
    "is_active": true,
    "is_admin": false
  },
  "candidate_id": 1
}
```

**Login:**

```http
POST /auth/login
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "securepass123"
}
```

### Using the Token

Include the token in the `Authorization` header for all protected endpoints:

```http
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

### Public vs Protected Routes

| Route Group | Auth Required |
|-------------|---------------|
| `/health`, `/version`, `/metrics`, `/` | No |
| `/auth/register`, `/auth/login` | No |
| `/auth/me` | Yes |
| All other routes | Yes |

---

## Rate Limiting & Security

### Rate Limiting

- **Limit:** 100 requests per 60-second sliding window per client IP
- **Response Headers:**
  - `X-RateLimit-Limit: 100`
  - `X-RateLimit-Remaining: <count>`
  - `Retry-After: <seconds>` (only on 429)

On limit breach, returns `429 Too Many Requests`.

### Security Headers

Every response includes:

| Header | Value |
|--------|-------|
| `X-Content-Type-Options` | `nosniff` |
| `X-Frame-Options` | `DENY` |
| `X-XSS-Protection` | `1; mode=block` |
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Content-Security-Policy` | `default-src 'self'; script-src 'self'; ...` |

### Request Logging

Every request receives:
- `X-Request-ID` (generated or passed in)
- `X-Response-Time` (duration in ms)

Logs exclude `/health`, `/metrics`, `/favicon.ico`.

---

## Error Handling

### Standard Error Response

```json
{
  "detail": "Error message describing what went wrong"
}
```

### HTTP Status Codes

| Code | Meaning |
|------|---------|
| `200` | Success |
| `201` | Created |
| `204` | No Content (success, no body) |
| `400` | Bad Request (invalid input) |
| `401` | Unauthorized (missing/invalid token) |
| `403` | Forbidden (insufficient permissions) |
| `404` | Not Found |
| `409` | Conflict (duplicate resource) |
| `429` | Too Many Requests (rate limit) |
| `500` | Internal Server Error |

---

## Endpoints

### 1. Health & Info

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/` | No | API root info |
| `GET` | `/health` | No | Health check |
| `GET` | `/version` | No | Version info |
| `GET` | `/metrics` | No | Event bus metrics |

---

#### `GET /`

Returns API root information.

**Response (200):**

```json
{
  "name": "CareerOS API",
  "version": "8.0.0",
  "docs": "/docs"
}
```

---

#### `GET /health`

Health check endpoint.

**Response (200):**

```json
{
  "status": "ok"
}
```

---

#### `GET /version`

Returns version information.

**Response (200):**

```json
{
  "version": "9.0.0",
  "name": "CareerOS"
}
```

---

#### `GET /metrics`

Returns event bus metrics for monitoring.

**Response (200):**

```json
{
  "event_bus": {
    "total_events": 150,
    "by_type": {
      "JOB_DISCOVERED": 45,
      "APPLICATION_CREATED": 20,
      "MATCH_FEEDBACK": 15
    }
  }
}
```

---

### 2. Authentication

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `POST` | `/auth/register` | No | Register new user |
| `POST` | `/auth/login` | No | Login with credentials |
| `GET` | `/auth/me` | JWT | Get current user |

---

#### `POST /auth/register`

Register a new user account. Creates a User, Subscription (free tier, 20 applications/month), and CandidateProfile.

**Request Body:**

```json
{
  "email": "string (required)",
  "username": "string (min 3 chars, required)",
  "password": "string (min 8 chars, required)",
  "full_name": "string (optional, default: '')"
}
```

**Response (201):**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "email": "user@example.com",
    "username": "johndoe",
    "full_name": "John Doe",
    "is_active": true,
    "is_admin": false
  },
  "candidate_id": 1
}
```

**Errors:**

| Code | Message |
|------|---------|
| `409` | `Email or username already registered` |

---

#### `POST /auth/login`

Authenticate with email and password.

**Request Body:**

```json
{
  "email": "string (required)",
  "password": "string (required)"
}
```

**Response (200):**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "email": "user@example.com",
    "username": "johndoe",
    "full_name": "John Doe",
    "is_active": true,
    "is_admin": false
  },
  "candidate_id": 1
}
```

**Errors:**

| Code | Message |
|------|---------|
| `401` | `Invalid email or password` |
| `403` | `Account is deactivated` |

---

#### `GET /auth/me`

Get the currently authenticated user profile.

**Headers:**

```http
Authorization: Bearer <token>
```

**Response (200):**

```json
{
  "id": 1,
  "email": "user@example.com",
  "username": "johndoe",
  "full_name": "John Doe",
  "is_active": true,
  "is_admin": false
}
```

**Errors:**

| Code | Message |
|------|---------|
| `401` | `Not authenticated` / `Invalid or expired token` |

---

### 3. Billing

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/billing/subscription` | JWT | Get current subscription |
| `POST` | `/billing/subscribe` | JWT | Subscribe to a plan |
| `POST` | `/billing/cancel` | JWT | Cancel subscription |

---

#### `GET /billing/subscription`

Get the current user subscription. Creates a free subscription if none exists.

**Response (200):**

```json
{
  "plan": "free",
  "status": "active",
  "monthly_applications": 5,
  "max_applications_per_month": 20,
  "price_monthly": 0.0
}
```

---

#### `POST /billing/subscribe`

Subscribe to a plan. Plans: `free`, `pro` ($29/mo, 200 apps), `enterprise` ($99/mo, 9999 apps).

**Query Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `plan` | string | yes | One of: `free`, `pro`, `enterprise` |

**Response (200):**

```json
{
  "plan": "pro",
  "status": "active",
  "monthly_applications": 0,
  "max_applications_per_month": 200,
  "price_monthly": 29.0
}
```

**Errors:**

| Code | Message |
|------|---------|
| `400` | `Invalid plan: {plan}. Choose from: ['free', 'pro', 'enterprise']` |

---

#### `POST /billing/cancel`

Cancel the current subscription.

**Response (200):**

```json
{
  "status": "canceled",
  "plan": "pro"
}
```

**Errors:**

| Code | Message |
|------|---------|
| `404` | `No active subscription` |

---

### 4. ATS Scanning

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `POST` | `/ats/scan` | JWT | Scan resume for ATS compatibility |
| `POST` | `/ats/optimize` | JWT | Get resume optimization suggestions |
| `POST` | `/ats/skill-gap` | JWT | Analyze skill gaps |

---

#### `POST /ats/scan`

Scan a resume against a job description for ATS compatibility, keyword matching, and formatting issues.

**Request Body:**

```json
{
  "resume_text": "string (required)",
  "job_description": "string (optional, default: '')",
  "candidate_skills": ["string"] (optional)
}
```

**Response (200):**

```json
{
  "overall_score": 82,
  "section_scores": {
    "contact": 100,
    "experience": 75,
    "skills": 90,
    "education": 80
  },
  "keyword_analysis": {
    "matched": ["python", "fastapi", "postgresql"],
    "missing": ["kubernetes", "aws"],
    "match_rate": 0.6
  },
  "formatting_issues": [
    "Use standard section headings",
    "Avoid tables in ATS-unfriendly formats"
  ],
  "recommendations": [
    "Add more keywords from the job description",
    "Quantify experience with metrics"
  ]
}
```

---

#### `POST /ats/optimize`

Get prioritized resume optimization suggestions with expected score impacts.

**Request Body:**

```json
{
  "resume_text": "string (required)",
  "job_description": "string (optional, default: '')",
  "candidate_skills": ["string"] (optional),
  "candidate_profile": {} (optional)
}
```

**Response (200):**

```json
{
  "current_score": 72,
  "optimized_score": 89,
  "optimizations": [
    {
      "priority": "high",
      "section": "skills",
      "suggestion": "Add Docker and Kubernetes to skills section",
      "expected_impact": "+8 points"
    }
  ],
  "estimated_improvement": 17
}
```

---

#### `POST /ats/skill-gap`

Analyze skill gaps between candidate and job requirements.

**Request Body:**

```json
{
  "candidate_skills": ["python", "fastapi", "postgresql"] (required),
  "job_description": "string (required)",
  "candidate_resume": "string (optional, default: '')",
  "proficiency_map": {} (optional)
}
```

**Response (200):**

```json
{
  "matched_skills": ["python", "postgresql"],
  "missing_skills": ["kubernetes", "aws", "terraform"],
  "partial_skills": [
    {
      "skill": "docker",
      "candidate_level": "basic",
      "required_level": "advanced"
    }
  ],
  "skill_match_rate": 0.4,
  "learning_suggestions": [
    {
      "skill": "kubernetes",
      "gap_severity": "critical",
      "suggestion": "Complete Kubernetes fundamentals course"
    }
  ]
}
```

---

### 5. Jobs

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/jobs` | JWT | List all jobs (paginated) |
| `GET` | `/jobs/{job_id}` | JWT | Get job by ID |
| `GET` | `/jobs/source/{source}` | JWT | Get jobs by source |

---

#### `GET /jobs`

List all jobs with pagination. Each job is annotated with the user applied status.

**Query Parameters:**

| Parameter | Type | Default | Range | Description |
|-----------|------|---------|-------|-------------|
| `page` | int | 1 | >=1 | Page number |
| `limit` | int | 20 | 1-100 | Items per page |

**Response (200):**

```json
{
  "items": [
    {
      "id": 1,
      "title": "AI Engineer",
      "company_name": "Example AI",
      "location": "Remote",
      "url": "https://example.com/jobs/123",
      "source": "remoteok",
      "description": "We are looking for an AI Engineer...",
      "remote": true,
      "tags": "python,pytorch,fastapi",
      "total_score": 85.5,
      "role_fit": 90.0,
      "skill_fit": 82.0,
      "experience_fit": 78.0,
      "seniority_fit": 85.0,
      "location_fit": 100.0,
      "compensation_fit": 70.0,
      "domain_fit": 88.0,
      "company_fit": 75.0,
      "sponsorship_fit": 100.0,
      "career_growth": 80.0,
      "applied": false,
      "created_at": "2026-09-05T10:30:00",
      "interview_probability": 0.72
    }
  ],
  "total": 127,
  "page": 1,
  "limit": 20
}
```

---

#### `GET /jobs/{job_id}`

Get a specific job by ID.

**Path Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `job_id` | int | Job ID |

**Response (200):** Same as single job item above.

**Errors:**

| Code | Message |
|------|---------|
| `404` | `Job not found` |

---

#### `GET /jobs/source/{source}`

Get jobs filtered by source (e.g., `linkedin`, `remoteok`, `remotive`, `yc_was`).

**Path Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `source` | string | Source identifier |

**Response (200):** Array of job objects.

---

### 6. Applications

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/applications` | JWT | List user applications |
| `POST` | `/applications` | JWT | Create new application |
| `GET` | `/applications/{app_id}` | JWT | Get application by ID |
| `PATCH` | `/applications/{app_id}/status` | JWT | Update application status |
| `GET` | `/applications/{app_id}/events` | JWT | Get application audit trail |
| `GET` | `/applications/{app_id}/documents` | JWT | Get application documents |
| `POST` | `/applications/{app_id}/documents` | JWT | Add document to application |
| `POST` | `/applications/{app_id}/approve` | JWT | Approve application |
| `POST` | `/applications/{app_id}/submit` | JWT | Submit application |
| `POST` | `/applications/{app_id}/reject` | JWT | Reject/withdraw application |
| `GET` | `/applications/{app_id}/package` | JWT | Get full application package |
| `POST` | `/applications/{app_id}/outcome` | JWT | Record application outcome |
| `GET` | `/applications/analytics/outcomes` | JWT | Get outcome analytics |

---

#### `GET /applications`

List all applications for the current user. Optionally filter by status.

**Query Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `status` | string | No | Filter by status (e.g., `applied`, `interview`, `offer`) |

**Response (200):**

```json
[
  {
    "id": 1,
    "job_id": 10,
    "status": "applied",
    "resume_path": "data/resumes/resume_10.pdf",
    "cover_letter_path": "data/cover_letters/cl_10.pdf",
    "quality_score": 85,
    "notes": "",
    "applied_at": "2026-09-05T12:00:00",
    "response_at": null,
    "interview_at": null,
    "offer_at": null,
    "created_at": "2026-09-05T11:30:00",
    "updated_at": "2026-09-05T12:00:00",
    "job_title": "AI Engineer",
    "company_name": "Example AI"
  }
]
```

---

#### `POST /applications`

Create a new application for a job. Checks for duplicates and valid job existence.

**Request Body:**

```json
{
  "job_id": 10 (required),
  "notes": "string (optional, default: '')"
}
```

**Response (201):** Application object with `status: "discovered"`.

**Errors:**

| Code | Message |
|------|---------|
| `409` | `Application already exists for this job` |
| `404` | `Job not found` |

---

#### `PATCH /applications/{app_id}/status`

Update application status with state machine validation.

**Path Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `app_id` | int | Application ID |

**Request Body:**

```json
{
  "status": "string (required)",
  "trigger": "string (optional, default: 'user_action')",
  "details": "string (optional, default: '')"
}
```

**Valid Statuses:**

```
discovered -> matched -> saved -> preparing -> ready -> applied
    -> assessment -> interview -> offer

Alternative exits: rejected, withdrawn, expired
```

**Response (200):** Updated application object.

**Errors:**

| Code | Message |
|------|---------|
| `400` | `Invalid status: {status}` or state machine validation error |

---

#### `GET /applications/{app_id}/events`

Get the audit trail for an application.

**Response (200):**

```json
[
  {
    "id": 1,
    "from_status": "discovered",
    "to_status": "matched",
    "trigger": "scoring",
    "details": "Job scored 85.5%",
    "created_at": "2026-09-05T11:30:00"
  }
]
```

---

#### `GET /applications/{app_id}/documents`

Get all documents (resumes, cover letters) for an application.

**Response (200):**

```json
[
  {
    "id": 1,
    "doc_type": "resume",
    "file_path": "data/resumes/resume_10.pdf",
    "quality_score": 85,
    "truth_level": "GENERATED",
    "created_at": "2026-09-05T11:45:00"
  }
]
```

---

#### `POST /applications/{app_id}/documents`

Add a document to an application.

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `doc_type` | string | required | `resume`, `cover_letter`, `portfolio` |
| `file_path` | string | required | Path to the document file |
| `quality_score` | int | 0 | Quality score (0-100) |
| `truth_level` | string | `GENERATED` | `VERIFIED`, `GENERATED`, or `USER_PROVIDED` |

**Response (201):** Document object.

---

#### `POST /applications/{app_id}/approve`

Approve an application (WAITING_FOR_REVIEW -> APPROVED).

**Response (200):** Updated application object.

---

#### `POST /applications/{app_id}/submit`

Submit an application (APPROVED -> SUBMITTED).

**Response (200):** Updated application object with `applied_at` timestamp.

---

#### `POST /applications/{app_id}/reject`

Reject or withdraw an application. Tries REJECTED first, falls back to WITHDRAWN.

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `reason` | string | `""` | Reason for rejection/withdrawal |

**Response (200):** Updated application object.

---

#### `GET /applications/{app_id}/package`

Get the full application package including application, documents, and events.

**Response (200):**

```json
{
  "application_id": 1,
  "job_id": 10,
  "status": "applied",
  "resume_path": "data/resumes/resume_10.pdf",
  "cover_letter_path": "data/cover_letters/cl_10.pdf",
  "resume_version": 2,
  "quality_score": 85,
  "documents": [...],
  "events": [...]
}
```

---

#### `POST /applications/{app_id}/outcome`

Record the final outcome of an application (one per app).

**Request Body:**

```json
{
  "final_status": "string (optional)",
  "response_time_days": 7 (optional),
  "interview_count": 2 (optional, default: 0),
  "offer_salary": 120000.0 (optional),
  "rejection_reason": "string (optional, default: '')",
  "lessons_learned": "string (optional, default: '')"
}
```

**Response (201):** Outcome object.

**Errors:**

| Code | Message |
|------|---------|
| `409` | `Outcome already recorded for this application` |

---

#### `GET /applications/analytics/outcomes`

Get outcome analytics for the current user.

**Response (200):**

```json
{
  "total_applications": 25,
  "total_outcomes": 18,
  "outcomes_by_status": {
    "offer": 3,
    "rejected": 10,
    "withdrawn": 5
  },
  "average_response_time_days": 12.5,
  "interview_rate": 0.32,
  "offer_rate": 0.12
}
```

---

### 7. Career Intelligence

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/career/analytics` | JWT | Career analytics overview |
| `GET` | `/career/strategy` | JWT | Career strategy recommendations |
| `GET` | `/career/recommendations` | JWT | Ranked job recommendations |
| `GET` | `/career/graph` | JWT | Career progression graph |
| `POST` | `/career/predict-interview` | JWT | Predict interview probability |

---

#### `GET /career/analytics`

Get career analytics overview for the current user.

**Response (200):**

```json
{
  "total_applications": 25,
  "by_status": {
    "applied": 15,
    "interview": 5,
    "offer": 3,
    "rejected": 2
  },
  "conversion_rates": {
    "application_to_interview": 0.32,
    "interview_to_offer": 0.6
  },
  "response_time_avg_days": 12.5,
  "source_breakdown": {
    "remoteok": 10,
    "linkedin": 8,
    "yc_was": 7
  }
}
```

---

#### `GET /career/strategy`

Get AI-powered career strategy recommendations.

**Response (200):**

```json
{
  "insights": [
    "Your interview rate is above average at 32%",
    "Remote applications have higher success rate (38%)"
  ],
  "action_items": [
    "Focus on remote AI Engineer roles",
    "Apply to more YC-backed startups"
  ],
  "summary": "Strong performance in AI/ML roles.",
  "timing_recommendation": "Apply Tuesday-Thursday mornings"
}
```

---

#### `GET /career/recommendations`

Get ranked job recommendations.

**Response (200):**

```json
[
  {
    "job_id": 15,
    "title": "Senior AI Engineer",
    "company": "Example AI",
    "interview_probability": 0.78,
    "combined_score": 92.5,
    "recommendation": "Strong match: Python, PyTorch, and LLM experience align well"
  }
]
```

---

#### `GET /career/graph`

Get career progression graph.

**Response (200):**

```json
{
  "nodes": [
    {"id": "junior_ml", "label": "Junior ML Engineer", "level": 1},
    {"id": "ml_engineer", "label": "ML Engineer", "level": 2},
    {"id": "senior_ml", "label": "Senior ML Engineer", "level": 3}
  ],
  "edges": [
    {"from": "junior_ml", "to": "ml_engineer", "label": "2-3 years"},
    {"from": "ml_engineer", "to": "senior_ml", "label": "3-5 years"}
  ]
}
```

---

#### `POST /career/predict-interview`

Predict interview probability for a specific job.

**Request Body:**

```json
{
  "fit_score": 85 (optional, default: 70),
  "source": "remoteok" (optional),
  "company": "Example AI" (optional)
}
```

**Response (200):**

```json
{
  "probability": 0.72,
  "confidence": "high",
  "factors": {
    "fit_score_boost": 0.15,
    "source_reliability": 0.1
  },
  "recommendation": "High probability - strong fit with reliable source"
}
```

---

### 8. Dashboard

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/dashboard/stats` | JWT | Dashboard overview stats |
| `GET` | `/dashboard/pipeline` | JWT | Application pipeline funnel |
| `GET` | `/dashboard/activity` | JWT | Recent activity feed |

---

#### `GET /dashboard/stats`

**Response (200):**

```json
{
  "total_jobs": 127,
  "total_applications": 25,
  "total_contacts": 12,
  "pending_followups": 3,
  "applications_by_status": {
    "discovered": 5,
    "matched": 3,
    "applied": 10,
    "interview": 5,
    "offer": 2
  },
  "jobs_by_source": {
    "remoteok": 45,
    "linkedin": 35,
    "yc_was": 25
  },
  "average_match_score": 78.5,
  "conversion_rate_pct": 32.0
}
```

---

#### `GET /dashboard/pipeline`

**Response (200):**

```json
{
  "funnel": [
    {"stage": "DISCOVERED", "count": 127},
    {"stage": "QUALIFIED", "count": 45},
    {"stage": "PREPARED", "count": 30},
    {"stage": "APPLIED", "count": 25},
    {"stage": "SCREENING", "count": 12},
    {"stage": "INTERVIEW", "count": 5},
    {"stage": "OFFER", "count": 2}
  ]
}
```

---

#### `GET /dashboard/activity`

**Response (200):**

```json
{
  "activity": [
    {
      "type": "status_change",
      "status": "interview",
      "job_title": "AI Engineer",
      "company": "Example AI",
      "created_at": "2026-09-05T14:30:00"
    }
  ]
}
```

---

### 9. Market Intelligence

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `POST` | `/intelligence/market/analyze` | JWT | Analyze job market data |
| `POST` | `/intelligence/negotiate` | JWT | Generate salary negotiation |
| `POST` | `/intelligence/trends/analyze` | JWT | Analyze skill demand trends |
| `POST` | `/intelligence/jobs/{job_id}/apply-package` | JWT | Generate apply package |

---

#### `POST /intelligence/market/analyze`

**Request Body:**

```json
{
  "jobs": [
    {
      "title": "AI Engineer",
      "description": "Looking for AI Engineer...",
      "company_name": "Example AI",
      "location": "Remote",
      "salary_min": 100000,
      "salary_max": 150000,
      "remote": true,
      "visa_sponsorship": false,
      "source": "remoteok",
      "skills": ["python", "pytorch", "fastapi"]
    }
  ],
  "days": 30 (optional, default: 30)
}
```

**Response (200):**

```json
{
  "total_jobs_analyzed": 127,
  "skill_demand": [
    {"skill": "python", "count": 95, "percentage": 0.75}
  ],
  "salary_distribution": {
    "average": 125000,
    "median": 120000,
    "min": 80000,
    "max": 200000
  },
  "remote_ratio": 0.72
}
```

---

#### `POST /intelligence/negotiate`

**Request Body:**

```json
{
  "offer": {
    "salary": 120000,
    "company": "Example AI",
    "role": "AI Engineer",
    "location": "Remote"
  },
  "market_data": {} (optional),
  "candidate_profile": {} (optional)
}
```

**Response (200):**

```json
{
  "recommended_counter": 135000,
  "justification": [
    "Market median for this role is $125,000",
    "Remote positions typically command 10-15% premium"
  ],
  "strategy": "Start with data-driven approach",
  "timing": "Counter within 48 hours",
  "fallback_options": [
    "Request signing bonus of $10,000",
    "Negotiate additional equity"
  ]
}
```

---

#### `POST /intelligence/trends/analyze`

**Request Body:**

```json
{
  "jobs": [...],
  "previous_jobs": [] (optional),
  "timeframe_months": 6 (optional, default: 6)
}
```

**Response (200):**

```json
{
  "rising_skills": [
    {"skill": "llm", "growth_rate": 0.45, "current_demand": 38}
  ],
  "declining_skills": [
    {"skill": "tensorflow", "growth_rate": -0.15}
  ],
  "stable_skills": [
    {"skill": "python", "growth_rate": 0.02}
  ],
  "market_shifts": "AI/ML roles increasingly require LLM experience"
}
```

---

#### `POST /intelligence/jobs/{job_id}/apply-package`

**Request Body:**

```json
{
  "form_fields": [
    {"field_name": "years_experience", "field_type": "number"}
  ] (optional)
}
```

**Response (200):**

```json
{
  "job_id": 10,
  "resume_path": "data/resumes/resume_10_tailored.pdf",
  "cover_letter_path": "data/cover_letters/cl_10_tailored.pdf",
  "form_responses": {"years_experience": "5"},
  "quality_score": 88,
  "estimated_ats_score": 82,
  "package_ready": true
}
```

---

### 10. Outreach

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `POST` | `/outreach/generate` | JWT | Generate personalized outreach messages |
| `POST` | `/outreach/linkedin/plan` | JWT | Plan LinkedIn outreach strategy |

---

#### `POST /outreach/generate`

**Request Body:**

```json
{
  "recipient": {
    "name": "Jane Smith",
    "role": "Engineering Manager",
    "company": "Example AI",
    "linkedin_url": "https://linkedin.com/in/janesmith",
    "shared_connections": ["John Doe"],
    "recent_posts": [{"title": "Hiring AI Engineers"}]
  },
  "candidate_profile": {
    "name": "John Doe",
    "title": "AI Engineer",
    "skills": ["python", "pytorch", "fastapi"],
    "experience_years": 5,
    "achievements": ["Built LLM pipeline serving 1M requests/day"]
  },
  "job_context": {
    "title": "AI Engineer",
    "description": "Looking for AI Engineer...",
    "company": "Example AI"
  },
  "channels": ["cold_email", "linkedin_dm"] (optional),
  "tone": "professional" (optional, default: "professional")
}
```

**Response (200):**

```json
{
  "cold_email": {
    "subject": "AI Engineer role at Example AI - Quick intro",
    "body": "Hi Jane, I noticed you're hiring AI Engineers...",
    "personalization_score": 0.85,
    "suggestions": ["Mention their recent blog post about LLMs"]
  },
  "linkedin_dm": {
    "body": "Hi Jane, I saw the AI Engineer opening...",
    "personalization_score": 0.82
  },
  "follow_up_strategy": {
    "first_follow_up": "3 days after initial outreach",
    "max_follow_ups": 2
  }
}
```

---

#### `POST /outreach/linkedin/plan`

**Request Body:**

```json
{
  "target_profiles": [
    {
      "name": "Jane Smith",
      "role": "Engineering Manager",
      "company": "Example AI",
      "linkedin_url": "https://linkedin.com/in/janesmith"
    }
  ],
  "candidate_profile": {
    "name": "John Doe",
    "title": "AI Engineer",
    "skills": ["python", "pytorch"],
    "experience_years": 5,
    "achievements": ["Built LLM pipeline"]
  }
}
```

**Response (200):**

```json
{
  "strategy": {
    "total_targets": 1,
    "daily_limits": {
      "connection_requests": 20,
      "messages": 50
    },
    "estimated_response_rate": 0.25
  },
  "messages": {
    "Jane Smith": {
      "connection_note": "Hi Jane, I'm an AI Engineer interested in Example AI...",
      "follow_up_dm": "Thanks for connecting! I'd love to learn more..."
    }
  }
}
```

---

### 11. Orchestration

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `POST` | `/orchestration/pipeline/create` | JWT | Create pipeline run |
| `GET` | `/orchestration/pipeline/{pipeline_id}` | JWT | Get pipeline status |
| `POST` | `/orchestration/pipeline/{pipeline_id}/pause` | JWT | Pause pipeline |
| `POST` | `/orchestration/pipeline/{pipeline_id}/resume` | JWT | Resume pipeline |
| `POST` | `/orchestration/events/publish` | JWT | Publish event |
| `GET` | `/orchestration/events/history` | JWT | Get event history |
| `POST` | `/orchestration/cron/add` | JWT | Add scheduled job |
| `GET` | `/orchestration/cron/jobs` | JWT | List scheduled jobs |
| `POST` | `/orchestration/cron/{job_id}/run` | JWT | Trigger cron job |
| `GET` | `/orchestration/cron/stats` | JWT | Get cron stats |

---

#### `POST /orchestration/pipeline/create`

**Request Body:**

```json
{
  "stages": ["search", "score", "apply", "notify"] (required),
  "context": {"user_id": 1} (optional, default: {}),
  "pipeline_id": "custom-id-123" (optional)
}
```

**Response (200):**

```json
{
  "pipeline_id": "pipe_abc123",
  "status": "created",
  "stages": ["search", "score", "apply", "notify"],
  "current_stage": null,
  "created_at": "2026-09-05T10:00:00"
}
```

---

#### `GET /orchestration/pipeline/{pipeline_id}`

**Response (200):**

```json
{
  "pipeline_id": "pipe_abc123",
  "status": "running",
  "stages": ["search", "score", "apply", "notify"],
  "current_stage": "score",
  "completed_stages": ["search"],
  "failed_stages": []
}
```

---

#### `POST /orchestration/pipeline/{pipeline_id}/pause`

**Response (200):**

```json
{
  "pipeline_id": "pipe_abc123",
  "status": "paused",
  "message": "Pipeline paused successfully"
}
```

---

#### `POST /orchestration/pipeline/{pipeline_id}/resume`

**Response (200):**

```json
{
  "pipeline_id": "pipe_abc123",
  "status": "running",
  "message": "Pipeline resumed successfully"
}
```

---

#### `POST /orchestration/events/publish`

**Query Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `event_type` | string | yes | e.g., `JOB_DISCOVERED`, `MATCH_FEEDBACK` |

**Request Body:**

```json
{
  "data": {"job_id": 10, "user_id": 1} (optional, default: {})
}
```

**Response (200):**

```json
{
  "event_type": "JOB_DISCOVERED",
  "subscribers_notified": 3
}
```

---

#### `GET /orchestration/events/history`

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `event_type` | string | null | Filter by event type |
| `limit` | int | 50 | Max events to return |

**Response (200):**

```json
{
  "events": [
    {
      "event_type": "JOB_DISCOVERED",
      "data": {"job_id": 10},
      "timestamp": "2026-09-05T10:30:00"
    }
  ],
  "total": 1
}
```

---

#### `POST /orchestration/cron/add`

**Request Body:**

```json
{
  "job_id": "daily_search_001" (required),
  "name": "Daily Job Search" (required),
  "handler_name": "daily_job_search" (required),
  "interval_seconds": 86400.0 (optional, default: 3600.0),
  "schedule": "0 9 * * *" (optional)
}
```

**Response (200):**

```json
{
  "job_id": "daily_search_001",
  "name": "Daily Job Search",
  "handler_name": "daily_job_search",
  "interval_seconds": 86400,
  "next_run": "2026-09-06T09:00:00",
  "status": "scheduled"
}
```

---

#### `GET /orchestration/cron/jobs`

**Response (200):**

```json
{
  "jobs": [
    {
      "job_id": "daily_search_001",
      "name": "Daily Job Search",
      "handler_name": "daily_job_search",
      "interval_seconds": 86400,
      "next_run": "2026-09-06T09:00:00",
      "status": "scheduled"
    }
  ]
}
```

---

#### `POST /orchestration/cron/{job_id}/run`

**Response (200):**

```json
{
  "job_id": "daily_search_001",
  "status": "running",
  "triggered_at": "2026-09-05T14:00:00"
}
```

---

#### `GET /orchestration/cron/stats`

**Response (200):**

```json
{
  "total_jobs": 3,
  "active_jobs": 2,
  "paused_jobs": 1,
  "total_runs_today": 5,
  "failed_runs_today": 0
}
```

---

### 12. Networking

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/networking/contacts` | JWT | List contacts |
| `POST` | `/networking/contacts` | JWT | Create contact |
| `GET` | `/networking/contacts/{contact_id}` | JWT | Get contact by ID |
| `DELETE` | `/networking/contacts/{contact_id}` | JWT | Delete contact |
| `POST` | `/networking/outreach/generate` | JWT | Generate outreach message |
| `GET` | `/networking/followups` | JWT | List follow-ups |
| `POST` | `/networking/followups` | JWT | Create follow-up |
| `POST` | `/networking/interview-prep` | JWT | Generate interview prep kit |

---

#### `GET /networking/contacts`

**Query Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `company` | string | No | Filter by company name |

**Response (200):**

```json
[
  {
    "id": 1,
    "name": "Jane Smith",
    "role": "Engineering Manager",
    "company_name": "Example AI",
    "email": "jane@example.com",
    "linkedin_url": "https://linkedin.com/in/janesmith",
    "notes": "Met at AI conference",
    "discovery_source": "job_description",
    "last_contacted_at": "2026-09-01T10:00:00",
    "created_at": "2026-08-15T09:00:00"
  }
]
```

---

#### `POST /networking/contacts`

**Request Body:**

```json
{
  "name": "Jane Smith" (required),
  "role": "Engineering Manager" (optional),
  "company_name": "Example AI" (optional),
  "email": "jane@example.com" (optional),
  "linkedin_url": "https://linkedin.com/in/janesmith" (optional),
  "notes": "Met at AI conference" (optional)
}
```

**Response (201):** Contact object.

---

#### `DELETE /networking/contacts/{contact_id}`

**Response:** `204 No Content`

**Errors:**

| Code | Message |
|------|---------|
| `404` | `Contact not found` |

---

#### `POST /networking/outreach/generate`

**Request Body:**

```json
{
  "contact_name": "Jane Smith" (required),
  "company": "Example AI" (optional),
  "job_title": "AI Engineer" (optional),
  "outreach_type": "recruiter_intro" (optional, default: "recruiter_intro")
}
```

**Response (200):**

```json
{
  "subject": "AI Engineer opportunity at Example AI",
  "body": "Hi Jane, I came across the AI Engineer role...",
  "outreach_type": "recruiter_intro",
  "tone": "professional",
  "personalization_score": 0.75,
  "suggestions": ["Mention specific company achievements"]
}
```

---

#### `GET /networking/followups`

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `status` | string | `pending` | Filter by status |

**Response (200):**

```json
[
  {
    "id": 1,
    "contact_name": "Jane Smith",
    "company": "Example AI",
    "job_title": "AI Engineer",
    "scheduled_date": "2026-09-10T10:00:00",
    "priority": "high",
    "status": "pending"
  }
]
```

---

#### `POST /networking/followups`

**Request Body:**

```json
{
  "contact_id": 1 (required),
  "contact_name": "Jane Smith" (required),
  "company": "Example AI" (optional),
  "job_title": "AI Engineer" (optional),
  "priority": "medium" (optional, default: "medium"),
  "notes": "string (optional)"
}
```

**Response (201):** FollowUp object.

---

#### `POST /networking/interview-prep`

**Request Body:**

```json
{
  "company": "Example AI" (required),
  "role": "AI Engineer" (required)
}
```

**Response (200):**

```json
{
  "company": "Example AI",
  "role": "AI Engineer",
  "behavioral_count": 10,
  "technical_count": 8,
  "technical_topics": ["Python", "Machine Learning", "System Design"],
  "checklist_count": 12,
  "tips_count": 5
}
```

---

### 13. Notifications

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/notifications/preferences` | JWT | Get notification preferences |
| `PUT` | `/notifications/preferences` | JWT | Update notification preferences |
| `POST` | `/notifications/test` | JWT | Send test notification |
| `GET` | `/notifications/status` | JWT | Get notification system status |

---

#### `GET /notifications/preferences`

**Response (200):**

```json
{
  "email_enabled": false,
  "email_address": "",
  "digest_frequency": "daily",
  "webhook_enabled": false,
  "webhook_url": "",
  "webhook_type": "custom",
  "notify_new_jobs": true,
  "notify_applications": true,
  "notify_followups": true,
  "notify_errors": true
}
```

---

#### `PUT /notifications/preferences`

**Request Body:** Same as above (all fields optional for partial update).

**Response (200):**

```json
{
  "status": "updated",
  "preferences": { ... }
}
```

---

#### `POST /notifications/test`

**Request Body:**

```json
{
  "type": "email" (required) - "email" or "webhook",
  "recipient": "string (optional)"
}
```

**Response (200):**

```json
{
  "status": "sent",
  "type": "email",
  "message": "Test notification sent successfully"
}
```

---

#### `GET /notifications/status`

**Response (200):**

```json
{
  "email_configured": true,
  "webhook_configured": false,
  "digest_frequency": "daily"
}
```

---

### 14. Policy

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/policy` | JWT | Get active agent policy |
| `PATCH` | `/policy` | JWT | Update agent policy |

---

#### `GET /policy`

**Response (200):**

```json
{
  "id": 1,
  "max_applications_per_day": 20,
  "min_match_score": 70.0,
  "min_salary": null,
  "remote_only": true,
  "allowed_roles": null,
  "excluded_companies": null,
  "require_human_approval": true,
  "is_active": true
}
```

---

#### `PATCH /policy`

**Request Body:** All fields optional (partial update).

```json
{
  "max_applications_per_day": 15,
  "min_match_score": 75.0,
  "min_salary": 80000.0,
  "remote_only": true,
  "require_human_approval": true
}
```

**Response (200):** Updated Policy object.

---

### 15. Tracking

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/tracking/events` | JWT | Get event bus events |
| `GET` | `/tracking/lifecycle` | JWT | Get application lifecycle summary |
| `GET` | `/tracking/outcomes` | JWT | Get outcome analytics |
| `GET` | `/tracking/funnel` | JWT | Get conversion funnel |
| `GET` | `/tracking/applications/{application_id}/timeline` | JWT | Get application timeline |

---

#### `GET /tracking/events`

**Query Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `event_name` | string | No | Filter by event name |

**Response (200):**

```json
{
  "events": [...],
  "count": 150
}
```

---

#### `GET /tracking/lifecycle`

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `days` | int | 90 | Analysis window in days |

**Response (200):** Lifecycle summary dict with status transitions and timing.

---

#### `GET /tracking/outcomes`

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `days` | int | 90 | Analysis window in days |

**Response (200):** Outcome summary dict.

---

#### `GET /tracking/funnel`

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `days` | int | 90 | Analysis window in days |

**Response (200):** Conversion funnel dict.

---

#### `GET /tracking/applications/{application_id}/timeline`

**Response (200):**

```json
{
  "timeline": [
    {
      "status": "discovered",
      "timestamp": "2026-09-05T10:00:00",
      "trigger": "search"
    },
    {
      "status": "applied",
      "timestamp": "2026-09-05T12:00:00",
      "trigger": "user_action"
    }
  ]
}
```

---

### 16. Feedback & Calibration

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `POST` | `/career/feedback` | JWT | Record match feedback |
| `GET` | `/career/feedback/stats` | JWT | Get feedback statistics |
| `POST` | `/career/calibrate` | JWT | Run calibration engine |
| `GET` | `/career/calibration/weights` | JWT | Get current calibration weights |

---

#### `POST /career/feedback`

**Request Body:**

```json
{
  "match_id": 5 (required),
  "job_id": 10 (required),
  "rating": 4 (required, 1-5),
  "application_id": 1 (optional),
  "recommendation_followed": 1 (optional) - 1=yes, 0=no,
  "reason": "Great role fit" (optional),
  "missing_signals": "Should have mentioned remote policy" (optional),
  "preferred_action": "apply" (optional)
}
```

**Response (201):**

```json
{
  "id": 1,
  "status": "recorded"
}
```

---

#### `GET /career/feedback/stats`

**Response (200):**

```json
{
  "total_feedback": 25,
  "average_rating": 3.8,
  "action_distribution": {
    "apply": 15,
    "save": 7,
    "ignore": 3
  },
  "recommendation_rate": 0.72,
  "missing_signals_summary": ["remote_policy", "salary_range"]
}
```

---

#### `POST /career/calibrate`

Run calibration engine from outcomes and feedback data.

**Response (200):**

```json
{
  "status": "completed",
  "calibration_samples": 25,
  "weights_updated": true,
  "improvement_estimate": 0.05
}
```

---

#### `GET /career/calibration/weights`

**Response (200):**

```json
{
  "role_fit": 0.30,
  "skill_fit": 0.25,
  "experience_fit": 0.15,
  "location_fit": 0.10,
  "technology_fit": 0.10,
  "company_preference": 0.05,
  "salary_fit": 0.05
}
```

---

## Schemas Reference

### User

| Field | Type | Description |
|-------|------|-------------|
| `id` | int | User ID |
| `email` | string | Email address |
| `username` | string | Username |
| `full_name` | string | Full name |
| `is_active` | bool | Account active status |
| `is_admin` | bool | Admin status |

### Token

| Field | Type | Description |
|-------|------|-------------|
| `access_token` | string | JWT token |
| `token_type` | string | Always "bearer" |
| `user` | User | User object |
| `candidate_id` | int | Candidate profile ID |

### Job

| Field | Type | Description |
|-------|------|-------------|
| `id` | int | Job ID |
| `title` | string | Job title |
| `company_name` | string | Company name |
| `location` | string | Job location |
| `url` | string | Job URL |
| `source` | string | Job source |
| `description` | string | Job description |
| `remote` | bool | Remote position |
| `tags` | string | Comma-separated tags |
| `total_score` | float | Overall match score |
| `role_fit` | float | Role fit score |
| `skill_fit` | float | Skill fit score |
| `experience_fit` | float | Experience fit score |
| `seniority_fit` | float | Seniority fit score |
| `location_fit` | float | Location fit score |
| `compensation_fit` | float | Compensation fit score |
| `domain_fit` | float | Domain fit score |
| `company_fit` | float | Company fit score |
| `sponsorship_fit` | float | Sponsorship fit score |
| `career_growth` | float | Career growth score |
| `applied` | bool | User has applied |
| `created_at` | datetime | Creation timestamp |
| `interview_probability` | float | Predicted probability |

### Application

| Field | Type | Description |
|-------|------|-------------|
| `id` | int | Application ID |
| `job_id` | int | Associated job ID |
| `status` | string | Current status |
| `resume_path` | string | Resume file path |
| `cover_letter_path` | string | Cover letter file path |
| `quality_score` | int | Quality score (0-100) |
| `notes` | string | User notes |
| `applied_at` | datetime | When applied |
| `response_at` | datetime | When response received |
| `interview_at` | datetime | Interview date |
| `offer_at` | datetime | Offer date |
| `created_at` | datetime | Creation timestamp |
| `updated_at` | datetime | Last update timestamp |
| `job_title` | string | Job title (joined) |
| `company_name` | string | Company name (joined) |

### Contact

| Field | Type | Description |
|-------|------|-------------|
| `id` | int | Contact ID |
| `name` | string | Contact name |
| `role` | string | Job role |
| `company_name` | string | Company |
| `email` | string | Email |
| `linkedin_url` | string | LinkedIn URL |
| `notes` | string | Notes |
| `discovery_source` | string | How discovered |
| `last_contacted_at` | datetime | Last contact date |
| `created_at` | datetime | Creation timestamp |

### Policy

| Field | Type | Description |
|-------|------|-------------|
| `id` | int | Policy ID |
| `max_applications_per_day` | int | Daily limit |
| `min_match_score` | float | Minimum match score |
| `min_salary` | float | Minimum salary |
| `remote_only` | bool | Remote only |
| `allowed_roles` | string | Allowed roles |
| `excluded_companies` | string | Excluded companies |
| `require_human_approval` | bool | Require approval |
| `is_active` | bool | Policy active |

---

## Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `LLM_PROVIDER` | LLM provider (openai/anthropic/ollama/litellm/openrouter) | Yes |
| `LLM_MODEL` | Model name | Yes |
| `OPENAI_API_KEY` | OpenAI API key | If using OpenAI |
| `ANTHROPIC_API_KEY` | Anthropic API key | If using Anthropic |
| `DATABASE_URL` | PostgreSQL/SQLite URL | Yes |
| `REDIS_URL` | Redis URL | No (uses in-memory) |
| `SENTRY_DSN` | Sentry DSN | No |
| `TELEGRAM_BOT_TOKEN` | Telegram bot token | For bot mode |
| `TELEGRAM_CHAT_ID` | Telegram chat ID | For bot mode |
| `APIFY_TOKEN` | Apify API token | For YC WAS scraper |
| `LOG_JSON` | Enable JSON logging | No |
| `LOG_LEVEL` | Logging level | No |
| `LOG_FILE` | Log file path | No |
| `ENVIRONMENT` | Environment name | No |
| `SECRET_KEY` | JWT secret key | Yes |
| `CORS_ORIGINS` | Allowed CORS origins | No |
