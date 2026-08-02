import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import NavBar from "../components/NavBar";
import { ReviewQueueItem, fetchQueue, getToken } from "../api";

export default function QueuePage() {
  const [items, setItems] = useState<ReviewQueueItem[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!getToken()) {
      window.location.href = "/";
      return;
    }
    fetchQueue()
      .then(setItems)
      .catch(() => setError("Could not load queue"));
  }, []);

  return (
    <div className="page">
      <NavBar />
      <h1>Review Queue</h1>
      {error && <p className="error">{error}</p>}
      <table>
        <thead>
          <tr>
            <th>Patient</th>
            <th>Drug</th>
            <th>Warnings</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.prescription_id}>
              <td>{item.patient_last_name ?? "—"}</td>
              <td>{item.drug_name ?? "—"}</td>
              <td>{item.warnings.join(", ") || "—"}</td>
              <td>
                <Link to={`/review/${item.prescription_id}`}>Review</Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
