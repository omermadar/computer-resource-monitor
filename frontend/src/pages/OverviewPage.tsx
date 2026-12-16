import { useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Plus, Server } from "lucide-react";
import { AddComputerModal } from "../components/AddComputerModal";
import { MetricBar } from "../components/MetricBar";
import { OsBadge, StatusBadge } from "../components/StatusBadge";
import type { ComputerView } from "../types/monitor";

interface OverviewPageProps {
  computers: ComputerView[];
  loading: boolean;
  onRefresh: () => void;
}

/** Overview dashboard displaying fleet KPIs, connection status, CPU/RAM bars, and active anomalies. */
export function OverviewPage({
  computers,
  loading,
  onRefresh,
}: OverviewPageProps) {
  const [showAdd, setShowAdd] = useState(false);

  const connectedCount = computers.filter((c) => c.status === "connected").length;
  const disconnectedCount = computers.filter((c) => c.status === "disconnected").length;
  const activeAnomalyTotal = computers.reduce(
    (acc, c) => acc + c.active_anomalies.length,
    0
  );

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Monitored Computers</h1>
          <p className="page-subtitle">
            Real-time CPU, RAM, and process telemetry across connected machines
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => setShowAdd(true)}>
          <Plus size={16} /> Add Computer
        </button>
      </div>

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">Total Computers</div>
          <div className="kpi-value">{computers.length}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Connected</div>
          <div className="kpi-value" style={{ color: "#4ade80" }}>
            {connectedCount}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Disconnected</div>
          <div
            className="kpi-value"
            style={{ color: disconnectedCount > 0 ? "#fca5a5" : "var(--ink-muted)" }}
          >
            {disconnectedCount}
          </div>
        </div>
        <div className={`kpi-card ${activeAnomalyTotal > 0 ? "danger" : ""}`}>
          <div className="kpi-label">Active Anomalies</div>
          <div
            className="kpi-value"
            style={{ color: activeAnomalyTotal > 0 ? "#fca5a5" : "var(--ink)" }}
          >
            {activeAnomalyTotal}
          </div>
        </div>
      </div>

      {loading && computers.length === 0 ? (
        <div className="empty-state">Loading monitored computers...</div>
      ) : computers.length === 0 ? (
        <div className="empty-state">
          <Server size={28} style={{ marginBottom: 8, opacity: 0.7 }} />
          <div style={{ fontSize: 15, color: "var(--ink)", marginBottom: 6 }}>
            No computers configured yet
          </div>
          <div style={{ fontSize: 13, marginBottom: 14 }}>
            Start an Agent on any Windows, Linux, or macOS host and add its IP:port.
          </div>
          <button className="btn btn-primary" onClick={() => setShowAdd(true)}>
            <Plus size={15} /> Add Computer
          </button>
        </div>
      ) : (
        <div className="card-grid">
          {computers.map((comp) => {
            const hasAnomalies = comp.active_anomalies.length > 0;
            const lm = comp.live_metrics;
            const ramSub = lm
              ? `${(lm.ram_used_mb / 1024).toFixed(1)} / ${(lm.ram_total_mb / 1024).toFixed(1)} GB`
              : undefined;

            return (
              <Link
                key={comp.id}
                to={`/computers/${comp.id}`}
                className={`card card-clickable ${hasAnomalies ? "anomaly-active" : ""}`}
              >
                <div className="card-header">
                  <div>
                    <h3 className="card-title">{comp.name}</h3>
                    <div className="card-meta mono">
                      {comp.host}:{comp.port}
                      {comp.logical_cpu_count ? ` · ${comp.logical_cpu_count} vCPU` : ""}
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                    <OsBadge osType={comp.os_type} />
                    <StatusBadge status={comp.status} />
                  </div>
                </div>

                {lm ? (
                  <>
                    <MetricBar
                      label="Total CPU"
                      value={lm.cpu_total_percent}
                      threshold={comp.total_cpu_threshold}
                    />
                    <MetricBar
                      label="Total RAM"
                      value={lm.ram_percent}
                      threshold={comp.ram_threshold_percent}
                      sublabel={ramSub}
                    />
                  </>
                ) : (
                  <div className="text-muted" style={{ fontSize: 13, padding: "14px 0" }}>
                    {comp.last_error
                      ? `Waiting for agent (${comp.last_error})`
                      : "Waiting for first poll..."}
                  </div>
                )}

                <div
                  style={{
                    marginTop: 14,
                    paddingTop: 10,
                    borderTop: "1px solid var(--border-subtle)",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    fontSize: 12,
                  }}
                >
                  <span className="text-muted">
                    {comp.monitored_processes.length} monitored{" "}
                    {comp.monitored_processes.length === 1 ? "process" : "processes"}
                  </span>

                  {hasAnomalies ? (
                    <span className="badge badge-danger">
                      <AlertTriangle size={12} /> {comp.active_anomalies.length}{" "}
                      {comp.active_anomalies.length === 1 ? "anomaly" : "anomalies"}
                    </span>
                  ) : (
                    <span className="text-muted">Healthy</span>
                  )}
                </div>
              </Link>
            );
          })}
        </div>
      )}

      {showAdd && (
        <AddComputerModal
          onClose={() => setShowAdd(false)}
          onCreated={() => onRefresh()}
        />
      )}
    </div>
  );
}
