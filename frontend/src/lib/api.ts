const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api";

export interface APIResponse<T> {
  data: T;
  source?: string;
}

async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
    ...options,
  });

  if (!res.ok) {
    throw new Error(`API error: ${res.status} ${res.statusText}`);
  }

  return res.json();
}

// ── Jobs ──

export async function searchJobs(params: {
  keywords?: string[];
  source?: string;
  min_score?: number;
  page?: number;
  limit?: number;
}) {
  return apiFetch<any>("/jobs/search", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

// ── ATS ──

export async function scanResume(resumeText: string, jobDescription?: string) {
  return apiFetch<any>("/ats/scan", {
    method: "POST",
    body: JSON.stringify({resume_text: resumeText, job_description: jobDescription}),
  });
}

export async function optimizeResume(resumeText: string, jobDescription?: string) {
  return apiFetch<any>("/ats/optimize", {
    method: "POST",
    body: JSON.stringify({resume_text: resumeText, job_description: jobDescription}),
  });
}

// ── Intelligence ──

export async function analyzeMarket(jobs: any[]) {
  return apiFetch<any>("/intelligence/market/analyze", {
    method: "POST",
    body: JSON.stringify({jobs}),
  });
}

export async function generateNegotiation(offer: any, marketData?: any) {
  return apiFetch<any>("/intelligence/negotiate", {
    method: "POST",
    body: JSON.stringify({offer, market_data: marketData}),
  });
}

// ── Outreach ──

export async function generateOutreach(recipient: any, channels?: string[]) {
  return apiFetch<any>("/outreach/generate", {
    method: "POST",
    body: JSON.stringify({recipient, channels}),
  });
}

// ── Orchestration ──

export async function createPipeline(stages: string[], context?: any) {
  return apiFetch<any>("/orchestration/pipeline/create", {
    method: "POST",
    body: JSON.stringify({stages, context}),
  });
}
