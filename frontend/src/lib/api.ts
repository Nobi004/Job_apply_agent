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

// ── API Fetch with JWT ────────────────────────────────────────────────
async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401) {
    removeToken();
    if (typeof window !== "undefined") {
      window.location.href = "/login";
    }
    throw new Error("Unauthorized");
  }

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(error.detail || `API error: ${res.status}`);
  }

  return res.json();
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
  user: User;
  candidate_id?: number;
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
  sections: { name: string; score: number; issues: string[] }[];
  keywords: { found: string[]; missing: string[] };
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
  return apiFetch<ATSScanResult>("/ats/scan", {
    method: "POST",
    body: JSON.stringify(data),
  });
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
  return apiFetch<SkillGapReport>("/ats/skill-gap", {
    method: "POST",
    body: JSON.stringify(data),
  });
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
