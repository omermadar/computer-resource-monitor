import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { RefreshCw } from "lucide-react";
import { api } from "../api/client";
import { EventTable } from "../components/EventTable";
import type {
  AnomalyEvent,
  AnomalyStatus,
  AnomalyType,
  ComputerView,
} from "../types/monitor";

/** Filterable, paginated Event History log querying persisted SQLite anomaly episodes. */
export function EventHistoryPage({ computers }: { computers: ComputerView[] }) {
  const [searchParams] = useSearchParams();
  const [computerId, setComputerId] = useState(
    searchParams.get("computer_id") ?? ""
  );
  const [processName, setProcessName] = useState("");
  const [anomalyType, setAnomalyType] = useState("");
  const [status, setStatus] = useState("");
  const [fromTime, setFromTime] = useState("");
  const [toTime, setToTime] = useState("");
  const [offset, setOffset] = useState(0);
  const limit = 25;

  const [events, setEvents] = useState<AnomalyEvent[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadEvents = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listEvents({
        computer_id: computerId ? Number(computerId) : undefined,
        process_name: processName.trim() || undefined,
        anomaly_type: (anomalyType as AnomalyType) || undefined,
        status: (status as AnomalyStatus) || undefined,
        from_time: fromTime ? new Date(fromTime).toISOString() : undefined,
        to_time: toTime ? new Date(toTime).toISOString() : undefined,
        limit,
        offset,
      });
      return res;
    } finally {
      setLoading(false);
    }
  }, [computerId, processName, anomalyType, status, fromTime, toTime, offset]);

  useEffect(() => {
    let cancelled = false;
    loadEvents()
      .then((res) => {
        if (!cancelled) {
          setEvents(res.items);
          setTotal(res.total);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load events");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [loadEvents]);

  const handleReset = () => {
    setComputerId("");
    setProcessName("");
    setAnomalyType("");
    setStatus("");
    setFromTime("");
    setToTime("");
    setOffset(0);
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Event History</h1>
          <p className="page-subtitle">
            Persistent anomaly log recorded by the Central Server even while the dashboard is closed
          </p>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <button className="btn btn-sm" onClick={handleReset}>
            Reset Filters
          </button>
          <button
            className="btn btn-primary btn-sm"
            onClick={() => {
              loadEvents()
                .then((res) => {
                  setEvents(res.items);
                  setTotal(res.total);
                })
                .catch((err) =>
                  setError(err instanceof Error ? err.message : "Failed to load events")
                );
            }}
            disabled={loading}
          >
            <RefreshCw size={14} /> Refresh
          </button>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 16 }}>
        <div className="filters-bar">
          <div className="field">
            <label>Computer</label>
            <select
              className="select"
              value={computerId}
              onChange={(e) => {
                setComputerId(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">All Computers</option>
              {computers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>

          <div className="field">
            <label>Process Name</label>
            <input
              className="input"
              placeholder="e.g. python3"
              value={processName}
              onChange={(e) => {
                setProcessName(e.target.value);
                setOffset(0);
              }}
            />
          </div>

          <div className="field">
            <label>Anomaly Type</label>
            <select
              className="select"
              value={anomalyType}
              onChange={(e) => {
                setAnomalyType(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">All Types</option>
              <option value="total_cpu">Total CPU</option>
              <option value="core_cpu">Logical Core CPU</option>
              <option value="total_ram">Total RAM</option>
              <option value="process_cpu">Process CPU</option>
              <option value="process_ram">Process RAM</option>
            </select>
          </div>

          <div className="field">
            <label>Status</label>
            <select
              className="select"
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">All</option>
              <option value="active">Active</option>
              <option value="resolved">Resolved</option>
            </select>
          </div>

          <div className="field">
            <label>From Time</label>
            <input
              className="input"
              type="datetime-local"
              value={fromTime}
              onChange={(e) => {
                setFromTime(e.target.value);
                setOffset(0);
              }}
            />
          </div>

          <div className="field">
            <label>To Time</label>
            <input
              className="input"
              type="datetime-local"
              value={toTime}
              onChange={(e) => {
                setToTime(e.target.value);
                setOffset(0);
              }}
            />
          </div>
        </div>

        {error && (
          <div className="text-danger" style={{ fontSize: 13, marginBottom: 12 }}>
            {error}
          </div>
        )}

        <EventTable events={events} />

        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginTop: 14,
            fontSize: 12,
          }}
        >
          <span className="text-muted">
            Showing {events.length === 0 ? 0 : offset + 1}–{offset + events.length} of{" "}
            {total} events
          </span>
          <div style={{ display: "flex", gap: 8 }}>
            <button
              className="btn btn-sm"
              disabled={offset === 0}
              onClick={() => setOffset((o) => Math.max(o - limit, 0))}
            >
              Previous
            </button>
            <button
              className="btn btn-sm"
              disabled={offset + limit >= total}
              onClick={() => setOffset((o) => o + limit)}
            >
              Next
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
