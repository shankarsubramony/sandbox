"""HTTP client helpers shared by MCP tools and the UI chatbot."""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx

_DEFAULT_CONFIG = Path(__file__).resolve().parents[3] / "config" / "services.json"
SERVICES_CONFIG = Path(os.environ.get("SERVICES_CONFIG", str(_DEFAULT_CONFIG)))
API_KEY = os.environ.get("PROVIDER_API_KEYS", "dev-provider-key").split(",")[0].strip()
SERVICE_KEY = os.environ.get("SERVICE_API_KEYS", "dev-service-key").split(",")[0].strip()


class PipelineClient:
    """Read-only access to pipeline REST APIs."""

    def _load_services(self) -> dict[str, str]:
        if SERVICES_CONFIG.exists():
            return json.loads(SERVICES_CONFIG.read_text(encoding="utf-8"))
        return {}

    def _headers(self, api: str = "provider") -> dict[str, str]:
        key = SERVICE_KEY if api == "service" else API_KEY
        return {"X-API-Key": key}

    def _get(self, url: str, *, api: str = "provider") -> dict | list:
        try:
            resp = httpx.get(url, headers=self._headers(api), timeout=15.0)
            if resp.status_code == 404:
                return {"error": "not_found"}
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError as exc:
            return {"error": str(exc)}

    def _url(self, key: str, default: str) -> str:
        return self._load_services().get(key, default).rstrip("/")

    def list_prescriptions(self, limit: int = 50) -> list[dict]:
        data = self._get(f"{self._url('intake', 'http://localhost:8001')}/v1/prescriptions?limit={limit}")
        return data if isinstance(data, list) else []

    def resolve_by_external_reference(self, external_ref: str) -> str | None:
        for item in self.list_prescriptions():
            if item.get("external_reference_id", "").upper() == external_ref.upper():
                return item.get("prescription_id")
        return None

    def get_prescription(self, prescription_id: str) -> dict:
        data = self._get(f"{self._url('intake', 'http://localhost:8001')}/v1/prescriptions/{prescription_id}")
        return data if isinstance(data, dict) else {"error": "not_found"}

    def get_pipeline_status(self, prescription_id: str) -> dict:
        data = self._get(
            f"{self._url('coordinator', 'http://localhost:8009')}/v1/pipeline/{prescription_id}/status"
        )
        return data if isinstance(data, dict) else {"error": "not_found"}

    def get_shipping_status(self, prescription_id: str) -> dict:
        data = self._get(f"{self._url('shipping', 'http://localhost:8008')}/v1/shipping/{prescription_id}")
        return data if isinstance(data, dict) else {"error": "not_found"}

    def get_audit_trail(self, prescription_id: str) -> list[dict]:
        data = self._get(
            f"{self._url('audit', 'http://localhost:8010')}/v1/audit/{prescription_id}",
            api="service",
        )
        return data if isinstance(data, list) else []

    def get_review_queue(self) -> list[dict]:
        base = self._url("review", "http://localhost:8007")
        url = f"{base}/v1/review/queue"
        try:
            resp = httpx.get(url, headers={"Authorization": "Bearer dev"}, timeout=15.0)
            if resp.status_code == 401:
                login = httpx.post(
                    f"{base}/v1/review/login",
                    json={"username": "pharmacist", "password": "pharmacist"},
                    timeout=15.0,
                )
                token = login.json().get("access_token", "")
                resp = httpx.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=15.0)
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError:
            return []

    def summarize_prescription(self, prescription_id: str) -> str:
        rx = self.get_prescription(prescription_id)
        if rx.get("error"):
            return f"Prescription {prescription_id} not found."

        val = self._get(
            f"{self._url('validation', 'http://localhost:8003')}/v1/validation/{prescription_id}/result"
        )
        status = self.get_pipeline_status(prescription_id)

        patient = rx.get("patient", {})
        drug = rx.get("drug", {})
        lines = [
            f"**{rx.get('external_reference_id', prescription_id)}** — "
            f"{patient.get('first_name', '?')} {patient.get('last_name', '?')}, "
            f"{drug.get('name', '?')} ({drug.get('strength', '')})",
        ]
        if isinstance(val, dict) and not val.get("error"):
            lines.append(f"Validation: **{val.get('outcome', 'unknown')}**")
            warnings = val.get("warnings") or []
            if warnings:
                lines.append(
                    "Warnings: " + ", ".join(str(w.get("rule_id", w)) for w in warnings)
                )
        if isinstance(status, dict) and not status.get("error"):
            lines.append(
                f"Pipeline: **{status.get('status', '?')}** at step **{status.get('current_step', '?')}**"
            )
        return "\n".join(lines)

    def trace_prescription_json(self, prescription_id: str) -> str:
        services = self._load_services()
        stages: dict[str, object] = {
            "prescription_id": prescription_id,
            "intake": self.get_prescription(prescription_id),
            "validation": self._get(
                f"{self._url('validation', 'http://localhost:8003')}/v1/validation/{prescription_id}/result"
            ),
            "eligibility": self._get(
                f"{self._url('eligibility', 'http://localhost:8005')}/v1/eligibility/{prescription_id}/result"
            ),
            "prior_auth": self._get(
                f"{self._url('prior_auth', 'http://localhost:8006')}/v1/prior-auth/{prescription_id}"
            ),
            "review": self._get(
                f"{self._url('review', 'http://localhost:8007')}/v1/review/{prescription_id}"
            ),
            "pipeline": self.get_pipeline_status(prescription_id),
            "shipping": self.get_shipping_status(prescription_id),
            "audit": self.get_audit_trail(prescription_id),
        }
        pipeline = stages.get("pipeline")
        if isinstance(pipeline, dict) and not pipeline.get("error"):
            patient_id = (pipeline.get("context") or {}).get("patient_id")
            if patient_id:
                stages["patient"] = self._get(
                    f"{self._url('patient', 'http://localhost:8004')}/v1/patients/{patient_id}"
                )
        return json.dumps(stages, indent=2, default=str)
