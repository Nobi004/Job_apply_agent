const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api";
const KEY = "careeros_admin_token";

export function getAdminToken(): string | null {
  if (typeof window === "undefined") return null;
  return sessionStorage.getItem(KEY);
}
export function setAdminToken(t: string) {
  sessionStorage.setItem(KEY, t);
}
export function clearAdminToken() {
  sessionStorage.removeItem(KEY);
}

async function adminFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getAdminToken();
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers as Record<string, string>),
    },
    credentials: "include",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(typeof err.detail === "string" ? err.detail : `Admin API ${res.status}`);
  }
  return res.json();
}

export const staffLogin = (email: string, password: string, totp_code?: string) =>
  adminFetch<{ access_token: string }>("/admin/v1/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password, totp_code: totp_code || "" }),
  });
export async function staffLogout(): Promise<void> {
  try {
    await adminFetch("/admin/v1/auth/logout", { method: "POST" });
  } finally {
    clearAdminToken();
  }
}
export const staffStepUp = (password: string, totp_code?: string, recovery_code?: string) =>
  adminFetch("/admin/v1/auth/step-up", {
    method: "POST",
    body: JSON.stringify({ password, totp_code: totp_code || "", recovery_code: recovery_code || "" }),
  });
export const adminUsers = (cursor = 0) => adminFetch<{ items: unknown[]; next_cursor: number | null }>(`/admin/v1/users?cursor=${cursor}`);
export interface User360 {
  id: number;
  username: string;
  email_masked: string;
  is_active: boolean;
  email_verified: boolean;
  applications: number;
  recent_runs: { id: number; status: string }[];
  redacted: string[];
}
export interface FeatureAccess {
  feature: string;
  visible: boolean;
  enabled: boolean;
  reasons: string[];
  base_grant?: string;
  allowance?: number;
  consumed?: number;
  remaining?: number;
  policy_version?: string;
}
export interface UsageSummary {
  user_id: number;
  balance: Record<string, number>;
  entries: { meter: string; delta: number; type: string; reason: string }[];
}
export interface SupportCase {
  id: number;
  user_id: number;
  category: string;
  status: string;
}
export const adminOverview = (id: number) => adminFetch<User360>(`/admin/v1/users/${id}/overview`);
export const adminAccess = (id: number) =>
  adminFetch<{ user_id: number; features: FeatureAccess[] }>(`/admin/v1/users/${id}/effective-access`);
export const adminUsage = (id: number) => adminFetch<UsageSummary>(`/admin/v1/users/${id}/usage`);
export const adminRun = (id: number) => adminFetch(`/admin/v1/search-runs/${id}`);
export const adminAudit = (params: { limit?: number; actor?: string; action?: string; subject?: number } = {}) => {
  const q = new URLSearchParams();
  q.set("limit", String(params.limit ?? 100));
  if (params.actor) q.set("actor", params.actor);
  if (params.action) q.set("action", params.action);
  if (params.subject !== undefined) q.set("subject", String(params.subject));
  return adminFetch<{ items: AuditEvent[] }>(`/admin/v1/audit-events?${q.toString()}`);
};
export interface AuditEvent {
  id: number;
  user_id?: number | null;
  actor: string;
  action: string;
  resource?: string;
  resource_id?: string;
  reason?: string;
  result?: string;
  ip?: string;
  at?: string;
}
export const adminTrace = (id: number) => adminFetch(`/admin/v1/applications/${id}/trace`);
export const adminPreviewCommand = (body: unknown) =>
  adminFetch("/admin/v1/commands/preview", { method: "POST", body: JSON.stringify(body) });
export const adminCreateCommand = (body: unknown) =>
  adminFetch<{ id: number; status: string }>("/admin/v1/commands", { method: "POST", body: JSON.stringify(body) });
export const adminCases = () => adminFetch<{ items: SupportCase[] }>("/admin/v1/cases");
export const adminCreateCase = (user_id: number, category: string, summary: string) =>
  adminFetch<{ id: number; status: string }>("/admin/v1/cases", {
    method: "POST",
    body: JSON.stringify({ user_id, category, summary }),
  });
export const adminCompensate = (case_id: number, meter: string, units: number) =>
  adminFetch<{ id: number; status: string }>(`/admin/v1/cases/${case_id}/compensate`, {
    method: "POST",
    body: JSON.stringify({ meter, units }),
  });
export const adminReveal = (user_id: number) =>
  adminFetch<{ email?: string }>(`/admin/v1/users/${user_id}/reveal`, {
    method: "POST",
    body: JSON.stringify({ fields: ["email"] }),
  });
