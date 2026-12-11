const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api";

// ── Token Management ──────────────────────────────────────────────────
export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("careeros_token");
}

export function setToken(token: string): void {
  localStorage.setItem("careeros_token", token);
}

export function removeToken(): void {
  localStorage.removeItem("careeros_token");
}

// ── Shared error + auth helpers ───────────────────────────────────────
// FastAPI error bodies vary: string | {message} | [{loc,msg,type}] | missing.
function extractDetailMessage(detail: unknown, fallback: string): string {
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail)) {
    const msgs = detail
      .map((d) => (typeof d === "string" ? d : (d as { msg?: unknown } | null)?.msg))
      .filter((m): m is string => typeof m === "string" && m.length > 0);
    if (msgs.length > 0) return msgs.join("; ");
  } else if (detail && typeof detail === "object") {
    const msg = (detail as { message?: unknown }).message;
    if (typeof msg === "string" && msg) return msg;
  }
  return fallback;
}

async function readErrorBody(res: Response): Promise<unknown> {
  return res.json().catch(() => null);
}

function handleUnauthorized(): never {
  removeToken();
  if (typeof window !== "undefined") {
    // Never redirect when already on a public page: assigning the
    // same URL reloads the page, remounts the auth provider, refires
    // getMe, and loops forever — flooding the API into rate limits.
    const path = window.location.pathname;
    const isPublic =
      path === "/" ||
      path === "/admin" || path.startsWith("/admin/") ||
      ["/login", "/signup", "/verify", "/forgot", "/reset", "/callback"].some(
        (p) => path === p || path.startsWith(p + "/")
      );
    if (!isPublic) {
      window.location.href = "/login";
    }
  }
  throw new Error("Unauthorized");
}

function toFriendlyError(err: unknown): Error {
  if (typeof DOMException !== "undefined" && err instanceof DOMException && err.name === "AbortError") {
    return new Error("Request timed out, please retry");
  }
  if (err instanceof Error) return err;
  return new Error("Unexpected error, please retry");
}

// ── Silent session refresh ────────────────────────────────────────────
// Access tokens expire after about an hour. On a 401 we rotate the refresh
// token once and retry the request. Refresh tokens rotate on every use, so
// concurrent 401s share one in-flight refresh; a second use of the old token
// would look like reuse and revoke the session.
let refreshInFlight: Promise<boolean> | null = null;

const NO_REFRESH_PATHS = ["/auth/login", "/auth/refresh", "/auth/demo-login", "/auth/logout"];

function tryRefreshSession(): Promise<boolean> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    const refresh = typeof window !== "undefined" ? localStorage.getItem("careeros_refresh_token") : null;
    if (!refresh) return false;
    try {
      const res = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refresh }),
        credentials: "include",
      });
      if (!res.ok) return false;
      const data = (await res.json()) as TokenResponse;
      setToken(data.access_token);
      if (data.refresh_token) localStorage.setItem("careeros_refresh_token", data.refresh_token);
      return true;
    } catch {
      return false;
    } finally {
      refreshInFlight = null;
    }
  })();
  return refreshInFlight;
}

// ── API Fetch with JWT ────────────────────────────────────────────────
async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  retried = false
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 30000);

  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
      credentials: "include",
      signal: controller.signal,
    });

    clearTimeout(timeoutId);

    if (res.status === 401) {
      if (!retried && !NO_REFRESH_PATHS.includes(path) && (await tryRefreshSession())) {
        return apiFetch<T>(path, options, true);
      }
      handleUnauthorized();
    }

    if (!res.ok) {
      const body = await readErrorBody(res);
      const detail = (body as { detail?: unknown } | null)?.detail;
      const message = extractDetailMessage(detail, `API error: ${res.status}`);
      const err = new Error(message) as Error & { resend?: boolean; status?: number };
      if (detail && typeof detail === "object" && !Array.isArray(detail)) {
        err.resend = (detail as { resend?: unknown }).resend === true;
      }
      err.status = res.status;
      throw err;
    }

    if (res.status === 204) return undefined as T;
    return res.json().catch(() => {
      throw new Error("Unexpected response from server, please retry");
    });
  } catch (err) {
    clearTimeout(timeoutId);
    throw toFriendlyError(err);
  }
}

// ── Auth ──────────────────────────────────────────────────────────────
export interface User {
  id: number;
  email: string;
  username: string;
  full_name: string;
  is_active: boolean;
  is_admin: boolean;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  refresh_token?: string;
  user: User;
  candidate_id?: number;
}

export async function verifyEmail(code: string): Promise<{ detail: string }> {
  return apiFetch<{ detail: string }>("/auth/verify", {
    method: "POST",
    body: JSON.stringify({ code }),
  });
}

export async function resendCode(): Promise<{ detail: string }> {
  return apiFetch<{ detail: string }>("/auth/resend", {
    method: "POST",
  });
}

export async function forgotPassword(email: string): Promise<{ detail: string }> {
  return apiFetch<{ detail: string }>("/auth/forgot", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export async function resetPassword(data: {
  email: string;
  code: string;
  new_password: string;
}): Promise<{ detail: string }> {
  return apiFetch<{ detail: string }>("/auth/reset", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function logoutEverywhere(): Promise<{ detail: string }> {
  return apiFetch<{ detail: string }>("/auth/logout-everywhere", {
    method: "POST",
  });
}

export function googleLoginUrl(): string {
  return `${API_BASE}/auth/google/login`;
}

// ── Resumes ─────────────────────────────────────────────────────────────
export interface ResumeItem {
  id: number;
  label?: string | null;
  role_tag?: string | null;
  original_filename?: string | null;
  mime?: string | null;
  parse_source?: string | null;
  parsed?: Record<string, any> | null;
  ats_last_score?: number | null;
  ats_checked_at?: string | null;
  is_primary?: boolean | null;
}

export async function listResumes(): Promise<ResumeItem[]> {
  return apiFetch<ResumeItem[]>("/resumes");
}

export async function getResume(id: number): Promise<ResumeItem> {
  return apiFetch<ResumeItem>(`/resumes/${id}`);
}

export interface ResumeText {
  id: number;
  filename?: string | null;
  text: string;
  truncated: boolean;
  char_count: number;
}

export async function getResumeText(id: number): Promise<ResumeText> {
  return apiFetch<ResumeText>(`/resumes/${id}/text`);
}

export async function uploadResume(file: File, label: string, role_tag: string): Promise<ResumeItem> {
  const token = getToken();
  const headers: Record<string, string> = {};
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const form = new FormData();
  form.append("file", file);
  form.append("label", label);
  form.append("role_tag", role_tag);
  let res: Response;
  try {
    res = await fetch(`${API_BASE}/resumes`, {
      method: "POST",
      headers,
      body: form,
      credentials: "include",
    });
  } catch (err) {
    throw toFriendlyError(err);
  }
  if (res.status === 401) {
    handleUnauthorized();
  }
  if (!res.ok) {
    const body = await readErrorBody(res);
    const detail = (body as { detail?: unknown } | null)?.detail;
    throw new Error(extractDetailMessage(detail, `Upload failed: ${res.status}`));
  }
  return res.json().catch(() => {
    throw new Error("Unexpected response from server, please retry");
  });
}

export async function deleteResume(id: number): Promise<void> {
  await apiFetch<void>(`/resumes/${id}`, { method: "DELETE" });
}

export async function setPrimaryResume(id: number): Promise<ResumeItem> {
  return apiFetch<ResumeItem>(`/resumes/${id}/primary`, { method: "PATCH" });
}

export async function confirmResumeImport(
  id: number,
  fields: Record<string, any>,
  mark_primary: boolean
): Promise<{ merged: Record<string, number>; resume_id: number }> {
  return apiFetch(`/resumes/${id}/confirm`, {
    method: "POST",
    body: JSON.stringify({ fields, mark_primary }),
  });
}

export async function checkAts(data: {
  resume_id: number;
  job_id?: number;
  jd_text?: string;
}): Promise<{ score: number; gaps: string[]; suggestions: string[]; resume_id: number; job_id?: number }> {
  return apiFetch("/ats/check", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function recommendResume(
  jobId: number
): Promise<{ resume_id: number | null; score: number }> {
  return apiFetch(`/applications/recommend-resume?job_id=${jobId}`);
}

export async function register(data: {
  email: string;
  username: string;
  password: string;
  full_name?: string;
}): Promise<TokenResponse> {
  return apiFetch<TokenResponse>("/auth/register", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function login(data: {
  email: string;
  password: string;
}): Promise<TokenResponse> {
  return apiFetch<TokenResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function demoLogin(): Promise<TokenResponse> {
  return apiFetch<TokenResponse>("/auth/demo-login", {
    method: "POST",
  });
}

export async function getMe(): Promise<User> {
  return apiFetch<User>("/auth/me");
}

// ── Dashboard ─────────────────────────────────────────────────────────
export interface DashboardStats {
  total_jobs: number;
  total_applications: number;
  total_contacts: number;
  pending_followups: number;
  applications_by_status: Record<string, number>;
  jobs_by_source: Record<string, number>;
  average_match_score: number;
  conversion_rate_pct: number;
}

export interface PipelineStage {
  stage: string;
  count: number;
}

export interface ActivityItem {
  type: string;
  status: string;
  job_title: string;
  company: string;
  created_at: string;
}

export async function getDashboardStats(): Promise<DashboardStats> {
  return apiFetch<DashboardStats>("/dashboard/stats");
}

export async function getDashboardPipeline(): Promise<{
  funnel: PipelineStage[];
}> {
  return apiFetch<{ funnel: PipelineStage[] }>("/dashboard/pipeline");
}

export async function getDashboardActivity(): Promise<{
  activity: ActivityItem[];
}> {
  return apiFetch<{ activity: ActivityItem[] }>("/dashboard/activity");
}

// ── Career ────────────────────────────────────────────────────────────
export interface CareerAnalytics {
  period_days: number;
  total_applications: number;
  applied: number;
  responded: number;
  interviews: number;
  offers: number;
  rejected: number;
  response_rate: number;
  interview_rate: number;
  offer_rate: number;
  avg_response_days: number;
  avg_interview_days: number;
}

export interface TimingRecommendation {
  best_days: string[];
  best_hours: number[];
  worst_days: string[];
  worst_hours: number[];
  best_period: string;
  note: string;
}

export interface CareerStrategy {
  period_days: number;
  overview: CareerAnalytics;
  insights: string[];
  source_breakdown: any[];
  company_breakdown: any[];
  trends: any[];
  quality_correlation: any;
  feature_weights: any;
  improvement_suggestions: string[];
  timing_recommendation: TimingRecommendation;
  action_items: string[];
}

export async function getCareerAnalytics(): Promise<CareerAnalytics> {
  return apiFetch<CareerAnalytics>("/career/analytics");
}

export async function getCareerStrategy(): Promise<CareerStrategy> {
  return apiFetch<CareerStrategy>("/career/strategy");
}

// ── Jobs ──────────────────────────────────────────────────────────────
export interface Job {
  id: number;
  title: string;
  company_name: string;
  location: string | null;
  url: string | null;
  source: string | null;
  description: string | null;
  remote: boolean | null;
  tags: string | null;
  total_score: number;
  applied: boolean;
  role_fit: number;
  skill_fit: number;
  experience_fit: number;
  seniority_fit: number;
  location_fit: number;
  compensation_fit: number;
  domain_fit: number;
  company_fit: number;
  sponsorship_fit: number;
  career_growth: number;
  created_at: string | null;
  interview_probability: number | null;
}

export interface JobListResponse {
  items: Job[];
  total: number;
  page: number;
  limit: number;
}

export async function getJobs(
  page: number = 1,
  limit: number = 20
): Promise<JobListResponse> {
  return apiFetch<JobListResponse>(`/jobs?page=${page}&limit=${limit}`);
}

export async function getJob(jobId: number): Promise<Job> {
  return apiFetch<Job>(`/jobs/${jobId}`);
}

// ── Applications ──────────────────────────────────────────────────────
export interface Application {
  id: number;
  job_id: number;
  status: string;
  resume_path: string | null;
  cover_letter_path: string | null;
  quality_score: number | null;
  notes: string | null;
  applied_at: string | null;
  response_at: string | null;
  interview_at: string | null;
  offer_at: string | null;
  created_at: string | null;
  updated_at: string | null;
  job_title: string | null;
  company_name: string | null;
}

export interface Document {
  id: number;
  doc_type: string;
  file_path: string;
  quality_score: number | null;
  truth_level: string | null;
  created_at: string | null;
}

export async function getApplications(
  status?: string
): Promise<Application[]> {
  const params = status ? `?status=${status}` : "";
  return apiFetch<Application[]>(`/applications${params}`);
}

export async function getApplication(
  appId: number
): Promise<Application> {
  return apiFetch<Application>(`/applications/${appId}`);
}

export async function createApplication(
  jobId: number
): Promise<Application> {
  return apiFetch<Application>("/applications", {
    method: "POST",
    body: JSON.stringify({ job_id: jobId }),
  });
}

// ── Tracking ──────────────────────────────────────────────────────────
export interface LifecycleSummary {
  period_days: number;
  total_applications: number;
  by_status: Record<string, number>;
  applied: number;
  interviewed: number;
  offers: number;
  rejected: number;
  waiting_review: number;
  response_rate: number;
  interview_rate: number;
  offer_rate: number;
}

export interface FunnelData {
  period_days: number;
  discovered: number;
  prepared: number;
  applied: number;
  interviewed: number;
  offered: number;
  conversion_rates: Record<string, number>;
}

export async function getLifecycleSummary(
  days: number = 90
): Promise<LifecycleSummary> {
  return apiFetch<LifecycleSummary>(`/tracking/lifecycle?days=${days}`);
}

export async function getConversionFunnel(
  days: number = 90
): Promise<FunnelData> {
  return apiFetch<FunnelData>(`/tracking/funnel?days=${days}`);
}

// ── Jobs (extended) ───────────────────────────────────────────────────
export async function getJobsBySource(source: string): Promise<Job[]> {
  return apiFetch<Job[]>(`/jobs/source/${encodeURIComponent(source)}`);
}

export async function getCareerRecommendations(): Promise<any[]> {
  return apiFetch<any[]>("/career/recommendations");
}

export async function getCareerGraph(): Promise<{
  nodes: { id: number; label: string; node_type: string; level: number; metadata: any }[];
  edges: { from_node: number; to_node: number; probability: number; difficulty: string }[];
}> {
  return apiFetch("/career/graph");
}

export async function predictInterview(data: {
  fit_score: number;
  source?: string;
  company?: string;
}): Promise<{
  probability: number;
  probability_pct: number;
  confidence: string;
  factors: { factor: string; value: number; weight: number }[];
  recommendation: string;
}> {
  return apiFetch("/career/predict-interview", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

// ── Applications (extended) ───────────────────────────────────────────
export interface AppEvent {
  id: number;
  from_status: string | null;
  to_status: string;
  trigger: string | null;
  details: string | null;
  created_at: string | null;
}

export interface AppDocument {
  id: number;
  doc_type: string;
  file_path: string;
  quality_score: number | null;
  truth_level: string | null;
  created_at: string | null;
}

export interface AppPackage {
  application_id: number;
  job_id: number;
  status: string;
  resume_path: string | null;
  cover_letter_path: string | null;
  resume_version: number | null;
  quality_score: number | null;
  documents: AppDocument[];
  events: AppEvent[];
}

export interface Outcome {
  id: number;
  application_id: number;
  final_status: string;
  response_time_days: number | null;
  interview_count: number | null;
  offer_salary: number | null;
  rejection_reason: string | null;
  lessons_learned: string | null;
}

export async function updateApplicationStatus(
  appId: number,
  data: { status: string; trigger?: string; details?: string }
): Promise<Application> {
  return apiFetch<Application>(`/applications/${appId}/status`, {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}

export async function getAppEvents(appId: number): Promise<AppEvent[]> {
  return apiFetch<AppEvent[]>(`/applications/${appId}/events`);
}

export async function getAppDocuments(appId: number): Promise<AppDocument[]> {
  return apiFetch<AppDocument[]>(`/applications/${appId}/documents`);
}

export async function approveApplication(appId: number): Promise<Application> {
  return apiFetch<Application>(`/applications/${appId}/approve`, {
    method: "POST",
  });
}

export async function submitApplication(appId: number): Promise<Application> {
  return apiFetch<Application>(`/applications/${appId}/submit`, {
    method: "POST",
  });
}

export async function rejectApplication(
  appId: number,
  reason?: string
): Promise<Application> {
  const params = reason ? `?reason=${encodeURIComponent(reason)}` : "";
  return apiFetch<Application>(`/applications/${appId}/reject${params}`, {
    method: "POST",
  });
}

export async function getAppPackage(appId: number): Promise<AppPackage> {
  return apiFetch<AppPackage>(`/applications/${appId}/package`);
}

export async function recordOutcome(
  appId: number,
  data: {
    final_status: string;
    response_time_days?: number;
    interview_count?: number;
    offer_salary?: number;
    rejection_reason?: string;
    lessons_learned?: string;
  }
): Promise<Outcome> {
  return apiFetch<Outcome>(`/applications/${appId}/outcome`, {
    method: "POST",
    body: JSON.stringify(data),
  });
}

// ── ATS / Resume ──────────────────────────────────────────────────────
export interface ATSScanResult {
  overall_score: number;
  sections: { name: string }[];
  keywords: { found_count: number; found: string[]; missing: string[] };
  formatting_issues: string[];
  recommendations: string[];
}

export interface SkillGapReport {
  matched: string[];
  missing: string[];
  partial: string[];
  learning_suggestions: { skill: string; reason: string; resources: string[] }[];
}

export async function scanResume(data: {
  resume_text: string;
  job_description?: string;
  candidate_skills?: string[];
}): Promise<ATSScanResult> {
  const report = await apiFetch<{
    overall_score: number;
    sections_found: string[];
    sections_missing: string[];
    keyword_matches: number;
    matched_keywords?: string[];
    keyword_gaps: string[];
    formatting_issues: string[];
    content_issues: string[];
  }>("/ats/scan", {
    method: "POST",
    body: JSON.stringify(data),
  });
  const sectionsFound = report.sections_found ?? [];
  const sectionsMissing = report.sections_missing ?? [];
  const keywordGaps = report.keyword_gaps ?? [];
  const formattingIssues = report.formatting_issues ?? [];
  const contentIssues = report.content_issues ?? [];
  return {
    overall_score: report.overall_score,
    sections: sectionsFound.map((name) => ({ name })),
    keywords: { found_count: report.keyword_matches, found: report.matched_keywords ?? [], missing: keywordGaps },
    formatting_issues: formattingIssues,
    recommendations: [...contentIssues, ...sectionsMissing.map((name) => `Consider adding a ${name} section`)],
  };
}

export async function optimizeResume(data: {
  resume_text: string;
  job_description?: string;
  candidate_skills?: string[];
}): Promise<any> {
  return apiFetch("/ats/optimize", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function analyzeSkillGap(data: {
  candidate_skills: string[];
  job_description: string;
}): Promise<SkillGapReport> {
  const report = await apiFetch<{
    matched_skills: { skill: string }[];
    missing_skills: { skill: string }[];
    partial_matches: { candidate_skill: string; job_skill: string }[];
    learning_suggestions: { skill: string; name: string; priority: string; estimated_time: string }[];
  }>("/ats/skill-gap", {
    method: "POST",
    body: JSON.stringify(data),
  });
  const matched = report.matched_skills ?? [];
  const missing = report.missing_skills ?? [];
  const partial = report.partial_matches ?? [];
  const suggestions = report.learning_suggestions ?? [];
  return {
    matched: matched.map((item) => item.skill),
    missing: missing.map((item) => item.skill),
    partial: partial.map((item) => `${item.candidate_skill} → ${item.job_skill}`),
    learning_suggestions: suggestions.map((item) => ({
      skill: item.skill,
      reason: `${item.priority} priority · ${item.estimated_time}`,
      resources: [item.name],
    })),
  };
}

// ── Policy ────────────────────────────────────────────────────────────
export interface Policy {
  id: number;
  max_applications_per_day: number;
  min_match_score: number;
  min_salary: number | null;
  remote_only: boolean;
  allowed_roles: string | null;
  excluded_companies: string | null;
  require_human_approval: boolean;
  is_active: boolean;
}

export async function getPolicy(): Promise<Policy> {
  return apiFetch<Policy>("/policy");
}

export async function updatePolicy(data: Partial<Policy>): Promise<Policy> {
  return apiFetch<Policy>("/policy", {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}

// ── Notifications ─────────────────────────────────────────────────────
export interface NotificationPrefs {
  email_enabled: boolean;
  email_address: string;
  digest_frequency: string;
  webhook_enabled: boolean;
  webhook_url: string;
  webhook_type: string;
  notify_new_jobs: boolean;
  notify_applications: boolean;
  notify_followups: boolean;
  notify_errors: boolean;
}

export async function getNotificationPrefs(): Promise<NotificationPrefs> {
  return apiFetch<NotificationPrefs>("/notifications/preferences");
}

export async function updateNotificationPrefs(
  data: NotificationPrefs
): Promise<{ status: string; preferences: NotificationPrefs }> {
  return apiFetch("/notifications/preferences", {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

export async function testNotification(data: {
  type: string;
  recipient?: string;
}): Promise<any> {
  return apiFetch("/notifications/test", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

// ── Billing ───────────────────────────────────────────────────────────
export interface Subscription {
  plan: string;
  status: string;
  monthly_applications: number;
  max_applications_per_month: number;
  price_monthly: number;
}

export async function getSubscription(): Promise<Subscription> {
  return apiFetch<Subscription>("/billing/subscription");
}

export async function subscribe(plan: string): Promise<Subscription> {
  return apiFetch<Subscription>(`/billing/subscribe?plan=${plan}`, {
    method: "POST",
  });
}

export async function cancelSubscription(): Promise<{
  status: string;
  plan: string;
}> {
  return apiFetch("/billing/cancel", { method: "POST" });
}

// ── Networking / Contacts ─────────────────────────────────────────────
export interface Contact {
  id: number;
  name: string;
  role: string | null;
  company_name: string | null;
  email: string | null;
  linkedin_url: string | null;
  notes: string | null;
  discovery_source: string | null;
  last_contacted_at: string | null;
  created_at: string | null;
}

export interface FollowUp {
  id: number;
  contact_id: number | null;
  contact_name: string;
  company: string | null;
  job_title: string | null;
  scheduled_date: string | null;
  priority: string;
  status: string;
  notes: string | null;
}

export async function getContacts(
  company?: string
): Promise<Contact[]> {
  const params = company ? `?company=${encodeURIComponent(company)}` : "";
  return apiFetch<Contact[]>(`/networking/contacts${params}`);
}

export async function createContact(data: {
  name: string;
  role?: string;
  company_name?: string;
  email?: string;
  linkedin_url?: string;
  notes?: string;
}): Promise<Contact> {
  return apiFetch<Contact>("/networking/contacts", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function deleteContact(contactId: number): Promise<void> {
  await apiFetch(`/networking/contacts/${contactId}`, { method: "DELETE" });
}

export async function generateOutreach(data: {
  contact_name: string;
  company?: string;
  job_title?: string;
  outreach_type?: string;
}): Promise<{
  subject: string | null;
  body: string;
  outreach_type: string;
  tone: string;
  personalization_score: number;
  suggestions: string[];
}> {
  return apiFetch("/networking/outreach/generate", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function getFollowups(
  status?: string
): Promise<FollowUp[]> {
  const params = status ? `?status=${status}` : "";
  return apiFetch<FollowUp[]>(`/networking/followups${params}`);
}

export async function createFollowup(data: {
  contact_id?: number;
  contact_name: string;
  company?: string;
  job_title?: string;
  priority?: string;
  notes?: string;
}): Promise<FollowUp> {
  return apiFetch<FollowUp>("/networking/followups", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function generateInterviewPrep(data: {
  company: string;
  role: string;
}): Promise<{
  company: string;
  role: string;
  behavioral_count: number;
  technical_count: number;
  technical_topics: string[];
  checklist_count: number;
  tips_count: number;
}> {
  return apiFetch("/networking/interview-prep", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

// ── Feedback ──────────────────────────────────────────────────────────
export interface FeedbackStats {
  average_rating: number;
  action_distribution: Record<string, number>;
  recommendation_rate: number;
  missing_signals: string[];
}

export async function createFeedback(data: {
  match_id: number;
  job_id: number;
  rating: number;
  application_id?: number;
  recommendation_followed?: number;
  reason?: string;
  missing_signals?: string;
  preferred_action?: string;
}): Promise<{ id: number; status: string }> {
  return apiFetch("/career/feedback", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function getFeedbackStats(): Promise<FeedbackStats> {
  return apiFetch<FeedbackStats>("/career/feedback/stats");
}

// ── Profile ─────────────────────────────────────────────────────────
export interface Profile {
  id: number;
  user_id: number | null;
  name: string;
  email: string;
  phone: string | null;
  location: string | null;
  title: string | null;
  summary: string | null;
  years_experience: number | null;
  requires_sponsorship: boolean;
  willing_to_relocate: boolean;
}

export interface Skill {
  id: number;
  name: string;
  category: string | null;
  proficiency: string | null;
  years_experience: number | null;
  is_primary: boolean;
  truth_level: string;
}

export interface Experience {
  id: number;
  company: string;
  role: string;
  location: string | null;
  start_date: string | null;
  end_date: string | null;
  is_current: boolean;
  description: string | null;
}

export interface CareerPreferences {
  id: number;
  candidate_id: number;
  preferred_roles: string | null;
  min_salary: number | null;
  salary_currency: string | null;
  remote_only: boolean;
  preferred_locations: string | null;
  min_company_size: number | null;
  max_company_size: number | null;
  preferred_industries: string | null;
  excluded_companies: string | null;
}

export async function getProfile(): Promise<Profile> {
  return apiFetch<Profile>("/profile");
}

export async function updateProfile(data: Partial<Profile>): Promise<Profile> {
  return apiFetch<Profile>("/profile", {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

export async function getSkills(): Promise<Skill[]> {
  return apiFetch<Skill[]>("/profile/skills");
}

export async function addSkill(data: {
  name: string;
  category?: string;
  proficiency?: string;
  years_experience?: number;
  is_primary?: boolean;
}): Promise<Skill> {
  return apiFetch<Skill>("/profile/skills", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function deleteSkill(skillId: number): Promise<void> {
  await apiFetch(`/profile/skills/${skillId}`, { method: "DELETE" });
}

export async function getExperience(): Promise<Experience[]> {
  return apiFetch<Experience[]>("/profile/experience");
}

export async function addExperience(data: {
  company: string;
  role: string;
  location?: string;
  start_date?: string;
  end_date?: string;
  is_current?: boolean;
  description?: string;
}): Promise<Experience> {
  return apiFetch<Experience>("/profile/experience", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function deleteExperience(expId: number): Promise<void> {
  await apiFetch(`/profile/experience/${expId}`, { method: "DELETE" });
}

export async function getCareerPreferences(): Promise<CareerPreferences> {
  return apiFetch<CareerPreferences>("/profile/preferences");
}

export async function updateCareerPreferences(
  data: Partial<CareerPreferences>
): Promise<CareerPreferences> {
  return apiFetch<CareerPreferences>("/profile/preferences", {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

// ── Search Settings ────────────────────────────────────────────────
export interface SearchSettings {
  id: number;
  user_id: number;
  frequency: string;
  preferred_hour: number;
  timezone: string;
  keywords: string;
  sources: string;
  min_match_score: number;
  max_results_per_search: number;
  last_run_at: string | null;
  next_run_at: string | null;
}

export async function getSearchSettings(): Promise<SearchSettings> {
  return apiFetch<SearchSettings>("/profile/search-settings");
}

export async function updateSearchSettings(
  data: Partial<SearchSettings>
): Promise<SearchSettings> {
  return apiFetch<SearchSettings>("/profile/search-settings", {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

// ── Search Runs ────────────────────────────────────────────────────
export interface SearchRun {
  id: number;
  user_id: number;
  started_at: string | null;
  completed_at: string | null;
  status: string;
  sources_attempted: number;
  sources_succeeded: number;
  jobs_discovered: number;
  jobs_after_dedup: number;
  jobs_after_history_filter: number;
  jobs_matched: number;
  jobs_notified: number;
  error_message: string | null;
  duration_ms: number | null;
}

export interface SearchNowResponse {
  status: string;
  search_run_id: number;
  jobs_found: number;
  message: string;
}

export interface SearchMetrics {
  total_runs: number;
  completed_runs: number;
  failed_runs: number;
  total_jobs_discovered: number;
  total_jobs_matched: number;
  avg_duration_ms: number | null;
  avg_match_score: number | null;
  success_rate: number | null;
  source_health?: {
    overall?: { attempted: number; succeeded: number; rate_pct: number };
  } | null;
}

export interface SchedulerHealth {
  status: string;
  total_users: number;
  due_users: number;
  last_check: string | null;
}

export async function triggerSearch(): Promise<SearchNowResponse> {
  return apiFetch<SearchNowResponse>("/search/now", { method: "POST" });
}

export async function getSearchRuns(limit: number = 20): Promise<SearchRun[]> {
  return apiFetch<SearchRun[]>(`/search/runs?limit=${limit}`);
}

export async function getSearchRun(runId: number): Promise<SearchRun> {
  return apiFetch<SearchRun>(`/search/runs/${runId}`);
}

export async function getSearchMetrics(): Promise<SearchMetrics> {
  return apiFetch<SearchMetrics>("/search/metrics");
}

export async function getSchedulerHealth(): Promise<SchedulerHealth> {
  return apiFetch<SchedulerHealth>("/search/scheduler/health");
}

// ── Job Actions (Save/Ignore/Open) ─────────────────────────────────
export interface JobHistoryItem {
  id: number;
  title: string;
  company: string | null;
  location: string | null;
  url: string | null;
  match_score: number | null;
  saved: boolean;
  ignored: boolean;
  opened: boolean;
  first_seen_at: string | null;
  last_seen_at: string | null;
}

export async function saveJobAction(jobId: number): Promise<void> {
  await apiFetch(`/search/jobs/${jobId}/save`, { method: "POST" });
}

export async function ignoreJobAction(jobId: number): Promise<void> {
  await apiFetch(`/search/jobs/${jobId}/ignore`, { method: "POST" });
}

export async function unsaveJobAction(jobId: number): Promise<void> {
  await apiFetch(`/search/jobs/${jobId}/unsave`, { method: "POST" });
}

export async function openJobAction(jobId: number): Promise<void> {
  await apiFetch(`/search/jobs/${jobId}/open`, { method: "POST" });
}

export async function getSavedJobs(limit: number = 50): Promise<JobHistoryItem[]> {
  return apiFetch<JobHistoryItem[]>(`/search/jobs/saved?limit=${limit}`);
}

export async function getJobHistory(limit: number = 50): Promise<JobHistoryItem[]> {
  return apiFetch<JobHistoryItem[]>(`/search/history?limit=${limit}`);
}

// ── Telegram ───────────────────────────────────────────────────────
export interface TelegramStatus {
  connected: boolean;
  chat_id: string | null;
  notifications_enabled: boolean;
  digest_enabled: boolean;
  connected_at: string | null;
  deep_link: string | null;
}

export interface TelegramDeepLink {
  deep_link: string;
  bot_username: string;
  instructions: string;
}

export async function getTelegramStatus(): Promise<TelegramStatus> {
  return apiFetch<TelegramStatus>("/telegram/status");
}

export async function getTelegramDeepLink(): Promise<TelegramDeepLink> {
  return apiFetch<TelegramDeepLink>("/telegram/deep-link");
}

export async function disconnectTelegram(): Promise<void> {
  await apiFetch("/telegram/disconnect", { method: "POST" });
}

export async function updateTelegramSettings(data: {
  notifications_enabled?: boolean;
  digest_enabled?: boolean;
}): Promise<void> {
  await apiFetch("/telegram/settings", {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

export async function testTelegram(): Promise<void> {
  await apiFetch("/telegram/test", { method: "POST" });
}

export async function sendDigest(): Promise<void> {
  await apiFetch("/telegram/send-digest", { method: "POST" });
}

// ── Document Generation ──────────────────────────────────────────────

export async function generateResume(appId: number, resumeId?: number): Promise<Application> {
  const query = resumeId != null ? `?resume_id=${resumeId}` : "";
  return apiFetch<Application>(`/applications/${appId}/generate-resume${query}`, {
    method: "POST",
  });
}

export async function generateCoverLetter(
  appId: number,
  engine: string = "template",
  resumeId?: number
): Promise<Application> {
  const resumeQuery = resumeId != null ? `&resume_id=${resumeId}` : "";
  return apiFetch<Application>(
    `/applications/${appId}/generate-cover-letter?engine=${engine}${resumeQuery}`,
    { method: "POST" }
  );
}

export async function downloadDocument(
  appId: number,
  docType: "resume" | "cover_letter"
): Promise<Blob> {
  const token = getToken();
  const headers: Record<string, string> = {};
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(
    `${API_BASE}/applications/${appId}/download/${docType}`,
    { headers, credentials: "include" }
  ).catch((err) => {
    throw toFriendlyError(err);
  });

  if (res.status === 401) {
    handleUnauthorized();
  }

  if (!res.ok) {
    const body = await readErrorBody(res);
    const detail = (body as { detail?: unknown } | null)?.detail;
    throw new Error(extractDetailMessage(detail, `Download failed: ${res.status}`));
  }

  return res.blob();
}

export async function getApplicationDocuments(
  appId: number
): Promise<Document[]> {
  return apiFetch<Document[]>(`/applications/${appId}/documents`);
}
