import { FormEvent, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import NavBar from "../components/NavBar";
import { ReviewTask, approveReview, fetchReview, rejectReview, getToken } from "../api";

export default function DetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [task, setTask] = useState<ReviewTask | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!getToken() || !id) return;
    fetchReview(id).then(setTask).catch(() => setError("Not found"));
  }, [id]);

  async function onApprove(e: FormEvent) {
    e.preventDefault();
    if (!task || !id) return;
    const notes = String(new FormData(e.target as HTMLFormElement).get("notes") || "");
    try {
      await approveReview(id, task.version, notes);
      navigate("/queue");
    } catch {
      setError("Approve failed — version may be stale");
    }
  }

  async function onReject() {
    if (!task || !id) return;
    try {
      await rejectReview(id, task.version, "Rejected by pharmacist");
      navigate("/queue");
    } catch {
      setError("Reject failed");
    }
  }

  if (!task) return <div className="page">Loading…</div>;

  return (
    <div className="page">
      <NavBar />
      <p>
        <Link to={`/dashboard/${id}`}>View full pipeline trace</Link>
      </p>
      <h1>Review {task.drug_name}</h1>
      <p>Patient: {task.patient_last_name}</p>
      <pre>{JSON.stringify(task.evidence_snapshot, null, 2)}</pre>
      {error && <p className="error">{error}</p>}
      <form onSubmit={onApprove}>
        <label>
          Notes
          <textarea name="notes" rows={3} />
        </label>
        <button type="submit">Approve</button>
        <button type="button" onClick={onReject}>
          Reject
        </button>
      </form>
    </div>
  );
}
