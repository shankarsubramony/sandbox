export interface ReviewQueueItem {
  prescription_id: string;
  review_task_id: string;
  version: number;
  status: string;
  patient_last_name?: string;
  drug_name?: string;
  warnings: string[];
  created_at: string;
}

export interface ReviewTask extends ReviewQueueItem {
  evidence_snapshot: Record<string, unknown>;
  decision?: { action: string; notes?: string };
}

const TOKEN_KEY = "pharmacist_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export async function login(username: string, password: string): Promise<void> {
  const resp = await fetch("/api/review/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!resp.ok) throw new Error("Login failed");
  const data = await resp.json();
  setToken(data.access_token);
}

export async function fetchQueue(): Promise<ReviewQueueItem[]> {
  const resp = await fetch("/api/review/queue", {
    headers: { Authorization: `Bearer ${getToken()}` },
  });
  if (!resp.ok) throw new Error("Failed to load queue");
  return resp.json();
}

export async function fetchReview(id: string): Promise<ReviewTask> {
  const resp = await fetch(`/api/review/${id}`, {
    headers: { "X-API-Key": "dev-provider-key" },
  });
  if (!resp.ok) throw new Error("Not found");
  return resp.json();
}

export async function approveReview(id: string, version: number, notes?: string): Promise<void> {
  const resp = await fetch(`/api/review/${id}/approve`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${getToken()}`,
      "If-Match": String(version),
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ notes }),
  });
  if (!resp.ok) throw new Error("Approve failed");
}

export async function rejectReview(id: string, version: number, notes?: string): Promise<void> {
  const resp = await fetch(`/api/review/${id}/reject`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${getToken()}`,
      "If-Match": String(version),
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ notes }),
  });
  if (!resp.ok) throw new Error("Reject failed");
}
