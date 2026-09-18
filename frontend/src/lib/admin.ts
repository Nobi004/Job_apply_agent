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

export const staffLogin = (email: string, password: string) =>
  adminFetch<{ access_token: string }>("/admin/v1/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
export const adminUsers = (cursor = 0) => adminFetch<{ items: unknown[]; next_cursor: number | null }>(`/admin/v1/users?cursor=${cursor}`);
export const adminOverview = (id: number) => adminFetch(`/admin/v1/users/${id}/overview`);
export const adminAccess = (id: number) => adminFetch(`/admin/v1/users/${id}/effective-access`);
export const adminUsage = (id: number) => adminFetch(`/admin/v1/users/${id}/usage`);
export const adminRun = (id: number) => adminFetch(`/admin/v1/search-runs/${id}`);
export const adminAudit = () => adminFetch<{ items: unknown[] }>("/admin/v1/audit-events");
export const adminTrace = (id: number) => adminFetch(`/admin/v1/applications/${id}/trace`);
export const adminPreviewCommand = (body: unknown) =>
  adminFetch("/admin/v1/commands/preview", { method: "POST", body: JSON.stringify(body) });
export const adminCreateCommand = (body: unknown) =>
  adminFetch<{ id: number; status: string }>("/admin/v1/commands", { method: "POST", body: JSON.stringify(body) });
