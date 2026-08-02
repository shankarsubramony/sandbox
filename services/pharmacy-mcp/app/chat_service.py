"""Natural-language chat handler for the pharmacy pipeline copilot."""

from __future__ import annotations

import json
import re
from typing import Any

from app.pipeline_client import PipelineClient

UUID_PATTERN = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
    re.IGNORECASE,
)
RX_REF_PATTERN = re.compile(r"RX-\d{4}-\d{3,}", re.IGNORECASE)

HELP_TEXT = """I can answer questions about prescriptions in the pipeline. Try:

• How many prescriptions do we have?
• What's in the review queue?
• Status of RX-2026-001
• Audit trail for RX-2026-002
• Summarize prescription RX-2026-001
• List all prescriptions"""


class ChatService:
    """Maps user messages to pipeline queries and formats readable replies."""

    def __init__(self, client: PipelineClient | None = None) -> None:
        self.client = client or PipelineClient()

    def handle(self, message: str) -> str:
        """Return a chatbot reply for a natural-language message."""
        text = message.strip()
        if not text:
            return "Ask me about prescriptions, review queue, pipeline status, or audit trails."

        lower = text.lower()
        if lower in {"help", "?", "commands"} or "what can you" in lower:
            return HELP_TEXT

        if self._matches(lower, ("review queue", "pending review", "waiting for pharmacist", "in the queue")):
            return self._format_review_queue()

        if self._matches(lower, ("how many", "count", "number of")) and "prescription" in lower:
            return self._format_prescription_count()

        if self._matches(lower, ("list", "show all", "all prescription")):
            return self._format_prescription_list()

        prescription_id = self._resolve_prescription_id(text)
        if prescription_id:
            if self._matches(lower, ("audit", "trail", "history", "log")):
                return self._format_audit_trail(prescription_id)
            if self._matches(lower, ("trace", "full status", "every stage", "all stages")):
                return self._format_trace(prescription_id)
            if self._matches(lower, ("summarize", "summary", "overview")):
                return self.client.summarize_prescription(prescription_id)
            if self._matches(lower, ("status", "pipeline", "where is", "what is the")):
                return self._format_status(prescription_id)

        # Default: if we found an Rx ref/UUID, give a summary
        if prescription_id:
            return self.client.summarize_prescription(prescription_id)

        return (
            "I'm not sure how to answer that. "
            + HELP_TEXT
        )

    def _matches(self, text: str, phrases: tuple[str, ...]) -> bool:
        return any(phrase in text for phrase in phrases)

    def _resolve_prescription_id(self, text: str) -> str | None:
        uuid_match = UUID_PATTERN.search(text)
        if uuid_match:
            return uuid_match.group(0)
        ref_match = RX_REF_PATTERN.search(text)
        if ref_match:
            return self.client.resolve_by_external_reference(ref_match.group(0).upper())
        return None

    def _format_prescription_count(self) -> str:
        items = self.client.list_prescriptions()
        return f"There are **{len(items)}** prescription(s) in intake."

    def _format_prescription_list(self) -> str:
        items = self.client.list_prescriptions()
        if not items:
            return "No prescriptions found."
        lines = [f"**{len(items)} prescription(s):**", ""]
        for item in items:
            lines.append(
                f"• **{item.get('external_reference_id', '?')}** — "
                f"{item.get('patient_last_name', '?')} / {item.get('drug_name', '?')} "
                f"(`{item.get('prescription_id', '?')}`)"
            )
        return "\n".join(lines)

    def _format_review_queue(self) -> str:
        items = self.client.get_review_queue()
        if not items:
            return "The pharmacist review queue is **empty** — no pending prescriptions."
        lines = [f"**{len(items)} item(s) in the review queue:**", ""]
        for item in items:
            warnings = item.get("warnings") or []
            warn = f" ⚠ {', '.join(warnings)}" if warnings else ""
            lines.append(
                f"• **{item.get('patient_last_name', '?')}** — {item.get('drug_name', '?')}{warn}\n"
                f"  ID: `{item.get('prescription_id')}` · status: {item.get('status')}"
            )
        return "\n".join(lines)

    def _format_status(self, prescription_id: str) -> str:
        summary = self.client.summarize_prescription(prescription_id)
        pipeline = self.client.get_pipeline_status(prescription_id)
        if isinstance(pipeline, dict) and pipeline.get("error"):
            return summary + "\n\nPipeline has not been started yet."
        review = (pipeline.get("context") or {}).get("review") or {}
        lines = [summary, ""]
        if review:
            lines.append(f"Review status: **{review.get('status', '?')}**")
        shipping = self.client.get_shipping_status(prescription_id)
        if isinstance(shipping, dict) and not shipping.get("error"):
            tracking = (shipping.get("label") or {}).get("tracking_number")
            if tracking:
                lines.append(f"Tracking: **{tracking}**")
        return "\n".join(lines)

    def _format_audit_trail(self, prescription_id: str) -> str:
        events = self.client.get_audit_trail(prescription_id)
        if not isinstance(events, list) or not events:
            return f"No audit events found for `{prescription_id}`."
        ref = self._external_ref_for(prescription_id)
        header = f"**Audit trail — {ref or prescription_id}** ({len(events)} events)\n"
        lines = [header, ""]
        for event in events:
            details = event.get("details") or {}
            extra = ""
            if event.get("event") == "VALIDATION_COMPLETED":
                extra = f" ({details.get('outcome')})"
            elif event.get("event") == "SHIPPED":
                label = details.get("label") or {}
                if label.get("tracking_number"):
                    extra = f" — tracking {label['tracking_number']}"
            lines.append(
                f"{event.get('sequence')}. **{event.get('event')}** "
                f"at {event.get('timestamp', '?')[:19]}Z{extra}"
            )
        return "\n".join(lines)

    def _format_trace(self, prescription_id: str) -> str:
        trace = json.loads(self.client.trace_prescription_json(prescription_id))
        ref = self._external_ref_for(prescription_id)
        lines = [f"**Pipeline trace — {ref or prescription_id}**", ""]
        stage_labels = [
            ("intake", "Intake"),
            ("validation", "Validation"),
            ("patient", "Patient"),
            ("eligibility", "Eligibility"),
            ("prior_auth", "Prior auth"),
            ("review", "Review"),
            ("pipeline", "Coordinator"),
            ("shipping", "Shipping"),
        ]
        for key, label in stage_labels:
            data = trace.get(key)
            if not data or (isinstance(data, dict) and data.get("error")):
                lines.append(f"• {label}: not started")
                continue
            status = self._stage_status(key, data)
            lines.append(f"• {label}: **{status}**")
        audit = trace.get("audit")
        if isinstance(audit, list):
            lines.append(f"• Audit: **{len(audit)} event(s)**")
        return "\n".join(lines)

    def _stage_status(self, key: str, data: Any) -> str:
        if key == "intake":
            return str(data.get("status", "RECEIVED"))
        if key == "validation":
            return str(data.get("outcome", "unknown"))
        if key == "patient":
            return "resolved"
        if key == "eligibility":
            return str(data.get("status", "unknown"))
        if key == "prior_auth":
            return str(data.get("status", "unknown"))
        if key == "review":
            return str(data.get("status", "unknown"))
        if key == "pipeline":
            return f"{data.get('status', '?')} @ {data.get('current_step', '?')}"
        if key == "shipping":
            return str(data.get("status", "unknown"))
        return "ok"

    def _external_ref_for(self, prescription_id: str) -> str | None:
        rx = self.client.get_prescription(prescription_id)
        if isinstance(rx, dict) and not rx.get("error"):
            return rx.get("external_reference_id")
        return None
