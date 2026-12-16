import { Link } from "react-router-dom";
import type { AnomalyEvent } from "../types/monitor";

const TYPE_LABELS: Record<string, string> = {
  total_cpu: "Total CPU",
  core_cpu: "Logical Core CPU",
  total_ram: "Total RAM",
  process_cpu: "Process CPU",
  process_ram: "Process RAM",
};

function formatTime(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString();
}

/** Reusable anomaly episode table for both Event History and Computer Details views. */
export function EventTable({
  events,
  showComputerColumn = true,
}: {
  events: AnomalyEvent[];
  showComputerColumn?: boolean;
}) {
  if (events.length === 0) {
    return (
      <div className="empty-state">
        No anomaly events match the current filter.
      </div>
    );
  }

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Started</th>
            <th>Status</th>
            {showComputerColumn && <th>Computer</th>}
            <th>Anomaly Type</th>
            <th>Target</th>
            <th>Initial</th>
            <th>Peak</th>
            <th>Threshold</th>
            <th>Ended</th>
          </tr>
        </thead>
        <tbody>
          {events.map((ev) => (
            <tr key={ev.id} className={ev.status === "active" ? "row-breached" : ""}>
              <td className="num">{formatTime(ev.started_at)}</td>
              <td>
                <span
                  className={`badge ${
                    ev.status === "active" ? "badge-danger" : "badge-muted"
                  }`}
                >
                  {ev.status === "active" ? "Active" : "Resolved"}
                </span>
              </td>
              {showComputerColumn && (
                <td>
                  <Link
                    to={`/computers/${ev.computer_id}`}
                    style={{ color: "var(--ink)", fontWeight: 500 }}
                  >
                    {ev.computer_name}
                  </Link>
                </td>
              )}
              <td>{TYPE_LABELS[ev.anomaly_type] ?? ev.anomaly_type}</td>
              <td className="mono">{ev.target_label}</td>
              <td className="num">
                {ev.measured_value.toFixed(1)} {ev.unit}
              </td>
              <td className="num text-danger">
                {ev.peak_value.toFixed(1)} {ev.unit}
              </td>
              <td className="num text-muted">
                {ev.threshold_value.toFixed(1)} {ev.unit}
              </td>
              <td className="num text-muted">
                {ev.ended_at ? formatTime(ev.ended_at) : "Ongoing"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
