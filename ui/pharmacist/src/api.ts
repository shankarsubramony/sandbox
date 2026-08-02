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

export interface PrescriptionSummary {
  prescription_id: string;
  status: string;
  received_at: string;
  received_via: string;
  external_reference_id?: string;
  patient_last_name?: string;
  drug_name?: string;
}

export interface StageTrace {
  name: string;
  status: string;
  summary: string;
  detail: Record<string, unknown> | null;
}

export interface PrescriptionTrace {
  pipelineStatus: string | null;
  stages: StageTrace[];
}

const TOKEN_KEY = "pharmacist_token";
const PROVIDER_KEY = "dev-provider-key";
const SERVICE_KEY = "dev-service-key";

async function apiGet<T>(path: string, key: "provider" | "service" = "provider"): Promise<T | null> {
  const resp = await fetch(path, {
    headers: { "X-API-Key": key === "service" ? SERVICE_KEY : PROVIDER_KEY },
  });
  if (resp.status === 404) return null;
  if (!resp.ok) throw new Error(`Request failed: ${path}`);
  return resp.json();
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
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

export async function fetchPrescriptionList(): Promise<PrescriptionSummary[]> {
  return (await apiGet<PrescriptionSummary[]>("/api/intake")) ?? [];
}

export async function sendChatMessage(message: string): Promise<string> {
  const resp = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  if (!resp.ok) throw new Error("Chat request failed");
  const data = await resp.json();
  return data.reply;
}

export async function fetchPrescriptionTrace(prescriptionId: string): Promise<PrescriptionTrace> {
  const [intake, validation, eligibility, priorAuth, review, shipping, pipeline, audit] = await Promise.all([
    apiGet<Record<string, unknown>>(`/api/intake/${prescriptionId}`),
    apiGet<Record<string, unknown>>(`/api/validation/${prescriptionId}/result`),
    apiGet<Record<string, unknown>>(`/api/eligibility/${prescriptionId}/result`),
    apiGet<Record<string, unknown>>(`/api/prior-auth/${prescriptionId}`),
    apiGet<Record<string, unknown>>(`/api/review/${prescriptionId}`),
    apiGet<Record<string, unknown>>(`/api/shipping/${prescriptionId}`),
    apiGet<Record<string, unknown>>(`/api/pipeline/${prescriptionId}/status`),
    apiGet<Record<string, unknown>[]>(`/api/audit/${prescriptionId}`, "service"),
  ]);

  if (!intake) {
    throw new Error("Prescription not found");
  }

  const patientId = pipeline?.context && typeof pipeline.context === "object"
    ? (pipeline.context as Record<string, unknown>).patient_id
    : null;

  let patient: Record<string, unknown> | null = null;
  if (typeof patientId === "string") {
    patient = await apiGet<Record<string, unknown>>(`/api/patients/${patientId}`);
  }

  const stages: StageTrace[] = [
    {
      name: "1. Intake",
      status: String(intake.status ?? "RECEIVED"),
      summary: `${intake.patient && typeof intake.patient === "object" ? (intake.patient as Record<string, string>).last_name : "?"} — ${intake.drug && typeof intake.drug === "object" ? (intake.drug as Record<string, string>).name : "?"}`,
      detail: intake,
    },
    {
      name: "2. Validation",
      status: validation ? String(validation.outcome ?? "UNKNOWN") : "NOT STARTED",
      summary: validation
        ? `${validation.passed ? "Passed" : "Failed"}, ${Array.isArray(validation.warnings) ? validation.warnings.length : 0} warning(s)`
        : "Validation has not run yet",
      detail: validation,
    },
    {
      name: "3. Patient",
      status: patient ? "RESOLVED" : patientId ? "MISSING" : "NOT STARTED",
      summary: patient
        ? `Patient ID ${patient.patient_id ?? patientId}`
        : patientId
          ? `Expected patient ${patientId} not found`
          : "Patient resolution has not run yet",
      detail: patient,
    },
    {
      name: "4. Eligibility",
      status: eligibility ? String(eligibility.status ?? "UNKNOWN") : "NOT STARTED",
      summary: eligibility
        ? `PBM: ${eligibility.selected_pbm ?? "none selected"}`
        : "Eligibility check has not run yet",
      detail: eligibility,
    },
    {
      name: "5. Prior Auth",
      status: priorAuth ? String(priorAuth.status ?? "UNKNOWN") : "NOT STARTED",
      summary: priorAuth
        ? priorAuth.required === false
          ? "Not required"
          : String(priorAuth.status ?? "Pending evaluation")
        : "Prior auth has not run yet",
      detail: priorAuth,
    },
    {
      name: "6. Pharmacist Review",
      status: review ? String(review.status ?? "UNKNOWN") : "NOT STARTED",
      summary: review
        ? review.status === "PENDING"
          ? "Awaiting pharmacist decision"
          : String(review.decision && typeof review.decision === "object" ? (review.decision as Record<string, string>).action : review.status)
        : "Not enqueued for review yet",
      detail: review,
    },
    {
      name: "7. Pipeline Coordinator",
      status: pipeline ? String(pipeline.status ?? "UNKNOWN") : "NOT STARTED",
      summary: pipeline
        ? `Step: ${pipeline.current_step ?? "?"} · Completed: ${Array.isArray(pipeline.steps_completed) ? pipeline.steps_completed.join(" → ") : "none"}`
        : "Pipeline has not been started (run coordinator /start)",
      detail: pipeline,
    },
    {
      name: "8. Shipping",
      status: shipping ? String(shipping.status ?? "UNKNOWN") : "NOT STARTED",
      summary: shipping
        ? shipping.tracking_number
          ? `Tracking ${shipping.tracking_number}`
          : String(shipping.status ?? "Handoff recorded")
        : "Shipping handoff has not run yet",
      detail: shipping,
    },
    {
      name: "9. Audit Trail",
      status: audit && audit.length > 0 ? "RECORDED" : "EMPTY",
      summary: audit ? `${audit.length} event(s)` : "No audit events yet",
      detail: audit ? { events: audit } : null,
    },
  ];

  return {
    pipelineStatus: pipeline ? String(pipeline.status ?? "UNKNOWN") : null,
    stages,
  };
}
