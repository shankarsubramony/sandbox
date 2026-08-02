import { FormEvent, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import NavBar from "../components/NavBar";
import {
  PrescriptionSummary,
  StageTrace,
  fetchPrescriptionList,
  fetchPrescriptionTrace,
  getToken,
} from "../api";

function statusClass(status: string): string {
  const normalized = status.toLowerCase();
  if (["valid", "covered", "approved", "confirmed", "completed", "received", "shipped", "ok"].some((s) => normalized.includes(s))) {
    return "stage-ok";
  }
  if (["waiting", "pending", "in_progress", "coverage_conflict"].some((s) => normalized.includes(s))) {
    return "stage-warn";
  }
  if (["failed", "rejected", "denied", "not_covered", "error", "missing"].some((s) => normalized.includes(s))) {
    return "stage-bad";
  }
  return "stage-neutral";
}

function StageCard({ stage }: { stage: StageTrace }) {
  const [open, setOpen] = useState(false);
  return (
    <article className={`stage-card ${statusClass(stage.status)}`}>
      <header className="stage-header">
        <div>
          <h3>{stage.name}</h3>
          <p className="stage-summary">{stage.summary}</p>
        </div>
        <span className="stage-badge">{stage.status}</span>
      </header>
      {stage.detail && (
        <>
          <button type="button" className="link-button" onClick={() => setOpen(!open)}>
            {open ? "Hide details" : "Show details"}
          </button>
          {open && <pre>{JSON.stringify(stage.detail, null, 2)}</pre>}
        </>
      )}
    </article>
  );
}

export default function DashboardPage() {
  const { id: routeId } = useParams<{ id?: string }>();
  const [prescriptions, setPrescriptions] = useState<PrescriptionSummary[]>([]);
  const [rxId, setRxId] = useState(routeId ?? "");
  const [stages, setStages] = useState<StageTrace[]>([]);
  const [pipelineStatus, setPipelineStatus] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      window.location.href = "/";
      return;
    }
    fetchPrescriptionList()
      .then(setPrescriptions)
      .catch(() => setError("Could not load prescription list"));
  }, []);

  useEffect(() => {
    if (routeId) {
      setRxId(routeId);
      loadTrace(routeId);
    }
  }, [routeId]);

  async function loadTrace(id: string) {
    if (!id.trim()) return;
    setLoading(true);
    setError("");
    try {
      const trace = await fetchPrescriptionTrace(id.trim());
      setStages(trace.stages);
      setPipelineStatus(trace.pipelineStatus);
    } catch {
      setError("Could not load pipeline trace for that prescription ID");
      setStages([]);
      setPipelineStatus(null);
    } finally {
      setLoading(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    loadTrace(rxId);
  }

  return (
    <div className="page">
      <NavBar />
      <h1>Pipeline Dashboard</h1>
      <p className="muted">Track a prescription through every stage of the pipeline.</p>

      <form className="trace-form" onSubmit={onSubmit}>
        <label>
          Prescription ID
          <input
            value={rxId}
            onChange={(e) => setRxId(e.target.value)}
            placeholder="e.g. 5368c672-1e34-4a7f-a64b-4174168923c9"
          />
        </label>
        <button type="submit" disabled={loading || !rxId.trim()}>
          {loading ? "Loading…" : "Trace prescription"}
        </button>
      </form>

      {error && <p className="error">{error}</p>}

      {pipelineStatus && (
        <p className="pipeline-banner">
          Overall pipeline: <strong>{pipelineStatus}</strong>
        </p>
      )}

      {stages.length > 0 && (
        <section className="stage-grid">
          {stages.map((stage) => (
            <StageCard key={stage.name} stage={stage} />
          ))}
        </section>
      )}

      <section className="list-section">
        <h2>All prescriptions</h2>
        <table>
          <thead>
            <tr>
              <th>Patient</th>
              <th>Drug</th>
              <th>External ref</th>
              <th>Received</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {prescriptions.map((rx) => (
              <tr key={rx.prescription_id}>
                <td>{rx.patient_last_name ?? "—"}</td>
                <td>{rx.drug_name ?? "—"}</td>
                <td>{rx.external_reference_id ?? "—"}</td>
                <td>{new Date(rx.received_at).toLocaleString()}</td>
                <td>
                  <Link to={`/dashboard/${rx.prescription_id}`}>Trace</Link>
                  {" · "}
                  <Link to={`/review/${rx.prescription_id}`}>Review</Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
