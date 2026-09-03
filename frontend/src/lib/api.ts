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
