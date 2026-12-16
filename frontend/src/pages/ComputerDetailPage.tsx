import { Fragment, useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  ChevronDown,
  ChevronRight,
  Plus,
  Trash2,
} from "lucide-react";
import { api } from "../api/client";
import type { SparkPoint } from "../api/useLiveMetrics";
import { AddProcessModal } from "../components/AddProcessModal";
import { EventTable } from "../components/EventTable";
import { Sparkline } from "../components/Sparkline";
import { OsBadge, StatusBadge } from "../components/StatusBadge";
import type {
  AnomalyEvent,
  ComputerView,
  MonitoredProcessView,
} from "../types/monitor";

interface ComputerDetailPageProps {
  computers: ComputerView[];
  history: Record<number, SparkPoint[]>;
  onRefresh: () => void;
}

function parseOptionalNumber(raw: string): number | null {
  const trimmed = raw.trim();
  if (trimmed === "") return null;
  const num = Number(trimmed);
  return Number.isFinite(num) ? num : null;
}

/** Per-computer telemetry page: overall/per-core CPU, RAM, expandable process PIDs, thresholds, and scoped events. */
export function ComputerDetailPage({
  computers,
  history,
  onRefresh,
}: ComputerDetailPageProps) {
  const { id } = useParams();
  const computerId = Number(id);
  const navigate = useNavigate();

  const computer = computers.find((c) => c.id === computerId);

  const [cpuThreshInput, setCpuThreshInput] = useState("");
  const [ramThreshInput, setRamThreshInput] = useState("");
  const [coreInputs, setCoreInputs] = useState<string[]>([]);
  const [applyAllCore, setApplyAllCore] = useState("85");
  const [expandedPids, setExpandedPids] = useState<Record<number, boolean>>({});
  const [procDrafts, setProcDrafts] = useState<
    Record<number, { cpu: string; ram: string }>
  >({});

  const [showAddProc, setShowAddProc] = useState(false);
  const [events, setEvents] = useState<AnomalyEvent[]>([]);
  const [savingMsg, setSavingMsg] = useState<string | null>(null);
  const [savingKey, setSavingKey] = useState<string | null>(null);
  const [savedKey, setSavedKey] = useState<string | null>(null);

  const loadScopedEvents = useCallback(async () => {
    if (!Number.isFinite(computerId)) return;
    try {
      const res = await api.listEvents({ computer_id: computerId, limit: 20 });
      setEvents(res.items);
    } catch {
      // ignore transient errors
    }
  }, [computerId]);

  useEffect(() => {
    loadScopedEvents();
  }, [loadScopedEvents, computer?.active_anomalies.length]);

  useEffect(() => {
    if (!computer) return;
    setCpuThreshInput(
      computer.total_cpu_threshold === null ? "" : String(computer.total_cpu_threshold)
    );
    setRamThreshInput(
      computer.ram_threshold_percent === null
        ? ""
        : String(computer.ram_threshold_percent)
    );
    setCoreInputs(
      computer.core_thresholds.map((v) => (v === null ? "" : String(v)))
    );
    const nextDrafts: Record<number, { cpu: string; ram: string }> = {};
    for (const p of computer.monitored_processes) {
      nextDrafts[p.id] = {
        cpu: p.cpu_threshold_percent === null ? "" : String(p.cpu_threshold_percent),
        ram: p.ram_threshold_mb === null ? "" : String(p.ram_threshold_mb),
      };
    }
    setProcDrafts(nextDrafts);
  }, [
    computer?.id,
    computer?.total_cpu_threshold,
    computer?.ram_threshold_percent,
    computer?.core_thresholds.length,
    computer?.monitored_processes.length,
  ]);

  if (!computer) {
    return (
      <div className="empty-state">
        <div>Computer not found or loading...</div>
        <div style={{ marginTop: 12 }}>
          <Link to="/" className="btn">
            <ArrowLeft size={14} /> Back to Overview
          </Link>
        </div>
      </div>
    );
  }

  const flashSaved = (msg = "Saved", key?: string) => {
    setSavingMsg(msg);
    window.setTimeout(() => setSavingMsg(null), 1800);
    if (key) {
      setSavedKey(key);
      window.setTimeout(() => setSavedKey((curr) => (curr === key ? null : curr)), 1800);
    }
  };

  const runSave = async (key: string, action: () => Promise<void>, msg: string) => {
    setSavingKey(key);
    try {
      await action();
      onRefresh();
      await loadScopedEvents();
      flashSaved(msg, key);
    } finally {
      setSavingKey((curr) => (curr === key ? null : curr));
    }
  };

  const handleSaveSystemThresholds = (key: string) =>
    runSave(
      key,
      async () => {
        await api.updateComputer(computer.id, {
          total_cpu_threshold: parseOptionalNumber(cpuThreshInput),
          ram_threshold_percent: parseOptionalNumber(ramThreshInput),
        });
      },
      "Thresholds saved"
    );

  const handleSaveCoreThresholds = (override?: (number | null)[], key = "cores") =>
    runSave(
      key,
      async () => {
        await api.updateComputer(computer.id, {
          core_thresholds: override ?? coreInputs.map(parseOptionalNumber),
        });
        if (override) {
          setCoreInputs(override.map((v) => (v === null ? "" : String(v))));
        }
      },
      "Per-core thresholds updated"
    );

  const handleApplyAllCores = () => {
    const count =
      computer.live_metrics?.cpu_per_core.length ??
      computer.logical_cpu_count ??
      coreInputs.length;
    const val = parseOptionalNumber(applyAllCore);
    return handleSaveCoreThresholds(Array.from({ length: count }, () => val), "apply-all");
  };

  const handleSaveProcessThresholds = (proc: MonitoredProcessView) => {
    const draft = procDrafts[proc.id];
    if (!draft) return;
    return runSave(
      `proc-${proc.id}`,
      async () => {
        await api.updateMonitoredProcess(computer.id, proc.id, {
          cpu_threshold_percent: parseOptionalNumber(draft.cpu),
          ram_threshold_mb: parseOptionalNumber(draft.ram),
        });
      },
      `Updated ${proc.display_label}`
    );
  };

  const handleDeleteProcess = async (procId: number) => {
    await api.deleteMonitoredProcess(computer.id, procId);
    onRefresh();
    loadScopedEvents();
  };

  const handleDeleteComputer = async () => {
    if (!window.confirm(`Remove "${computer.name}" and its event history?`)) {
      return;
    }
    await api.deleteComputer(computer.id);
    onRefresh();
    navigate("/");
  };

  const lm = computer.live_metrics;
  const sparkPoints = history[computer.id] ?? [];
  const totalCpuBreached =
    lm !== null &&
    computer.total_cpu_threshold !== null &&
    lm.cpu_total_percent > computer.total_cpu_threshold;
  const totalRamBreached =
    lm !== null &&
    computer.ram_threshold_percent !== null &&
    lm.ram_percent > computer.ram_threshold_percent;

  return (
    <div>
      <div className="page-header">
        <div>
          <Link
            to="/"
            className="text-muted"
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 5,
              fontSize: 12,
              textDecoration: "none",
              marginBottom: 6,
            }}
          >
            <ArrowLeft size={13} /> Overview
          </Link>
          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            <h1 className="page-title">{computer.name}</h1>
            <OsBadge osType={computer.os_type} />
            <StatusBadge status={computer.status} />
            {savingMsg && <span className="badge badge-ok">{savingMsg}</span>}
          </div>
          <p className="page-subtitle mono">
            {computer.host}:{computer.port} · Poll {computer.poll_interval_sec}s
            {computer.logical_cpu_count ? ` · ${computer.logical_cpu_count} Logical CPUs` : ""}
            {computer.last_seen
              ? ` · Last seen ${new Date(computer.last_seen).toLocaleTimeString()}`
              : ""}
          </p>
        </div>

        <button className="btn btn-danger btn-sm" onClick={handleDeleteComputer}>
          <Trash2 size={14} /> Remove Computer
        </button>
      </div>

      {computer.status === "disconnected" && computer.last_error && (
        <div className="alert-banner">
          <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 600 }}>
            <AlertTriangle size={16} /> Agent Disconnected
          </div>
          <div style={{ fontSize: 13 }}>
            {computer.last_error}. Polling will reconnect automatically when the agent is reachable.
          </div>
        </div>
      )}

      {computer.active_anomalies.length > 0 && (
        <div className="alert-banner">
          <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 600 }}>
            <AlertTriangle size={16} /> {computer.active_anomalies.length} Active{" "}
            {computer.active_anomalies.length === 1 ? "Anomaly" : "Anomalies"}
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            {computer.active_anomalies.map((anom) => (
              <span key={anom.metric_key} className="badge badge-danger">
                {anom.target_label}: {anom.measured_value.toFixed(1)}
                {anom.unit} (limit {anom.threshold_value}
                {anom.unit}, peak {anom.peak_value.toFixed(1)}
                {anom.unit})
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="detail-grid">
        <div className={`card ${totalCpuBreached ? "anomaly-active" : ""}`}>
          <div className="section-header">
            <div>
              <div className="kpi-label">Overall CPU Usage</div>
              <div
                className={`kpi-value ${totalCpuBreached ? "text-danger" : ""}`}
                style={{ fontSize: 28 }}
              >
                {lm ? `${lm.cpu_total_percent.toFixed(1)}%` : "—"}
              </div>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <span className="text-muted" style={{ fontSize: 12 }}>
                Alert &gt;
              </span>
              <input
                className="input input-inline"
                type="number"
                min={0}
                max={100}
                step="0.5"
                value={cpuThreshInput}
                onChange={(e) => setCpuThreshInput(e.target.value)}
                placeholder="Off"
              />
              <span className="text-muted" style={{ fontSize: 12 }}>%</span>
              <button
                className={`btn btn-sm ${savedKey === "sys-cpu" ? "btn-saved" : ""}`}
                disabled={savingKey === "sys-cpu"}
                onClick={() => handleSaveSystemThresholds("sys-cpu")}
              >
                {savingKey === "sys-cpu"
                  ? "Saving..."
                  : savedKey === "sys-cpu"
                    ? "Saved ✓"
                    : "Save"}
              </button>
            </div>
          </div>
          <Sparkline
            values={sparkPoints.map((p) => p.cpu)}
            color={totalCpuBreached ? "#ef4444" : "#3b82f6"}
            threshold={computer.total_cpu_threshold}
          />
        </div>

        <div className={`card ${totalRamBreached ? "anomaly-active" : ""}`}>
          <div className="section-header">
            <div>
              <div className="kpi-label">Total RAM Usage</div>
              <div
                className={`kpi-value ${totalRamBreached ? "text-danger" : ""}`}
                style={{ fontSize: 28 }}
              >
                {lm ? `${lm.ram_percent.toFixed(1)}%` : "—"}
              </div>
              {lm && (
                <div className="text-muted num" style={{ fontSize: 12, marginTop: 2 }}>
                  {(lm.ram_used_mb / 1024).toFixed(2)} /{" "}
                  {(lm.ram_total_mb / 1024).toFixed(2)} GB ({lm.ram_used_mb.toFixed(0)} MB)
                </div>
              )}
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <span className="text-muted" style={{ fontSize: 12 }}>
                Alert &gt;
              </span>
              <input
                className="input input-inline"
                type="number"
                min={0}
                max={100}
                step="0.5"
                value={ramThreshInput}
                onChange={(e) => setRamThreshInput(e.target.value)}
                placeholder="Off"
              />
              <span className="text-muted" style={{ fontSize: 12 }}>%</span>
              <button
                className={`btn btn-sm ${savedKey === "sys-ram" ? "btn-saved" : ""}`}
                disabled={savingKey === "sys-ram"}
                onClick={() => handleSaveSystemThresholds("sys-ram")}
              >
                {savingKey === "sys-ram"
                  ? "Saving..."
                  : savedKey === "sys-ram"
                    ? "Saved ✓"
                    : "Save"}
              </button>
            </div>
          </div>
          <Sparkline
            values={sparkPoints.map((p) => p.ram)}
            color={totalRamBreached ? "#ef4444" : "#22c55e"}
            threshold={computer.ram_threshold_percent}
          />
        </div>
      </div>

      {/* Per-Logical-CPU Section */}
      <div className="card" style={{ marginBottom: 20 }}>
        <div className="section-header">
          <div>
            <h2 className="section-title">Logical CPUs (Per-Core Utilization)</h2>
            <div className="text-muted" style={{ fontSize: 12 }}>
              Individual thresholds per core (clear input to disable)
            </div>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
            <span className="text-muted" style={{ fontSize: 12 }}>
              Set all cores:
            </span>
            <input
              className="input input-inline"
              type="number"
              min={0}
              max={100}
              step="1"
              value={applyAllCore}
              onChange={(e) => setApplyAllCore(e.target.value)}
            />
            <button
              className={`btn btn-sm ${savedKey === "apply-all" ? "btn-saved" : ""}`}
              disabled={savingKey === "apply-all"}
              onClick={handleApplyAllCores}
            >
              {savingKey === "apply-all"
                ? "Applying..."
                : savedKey === "apply-all"
                  ? "Applied ✓"
                  : "Apply to all"}
            </button>
            <button
              className={`btn btn-primary btn-sm ${savedKey === "cores" ? "btn-saved" : ""}`}
              disabled={savingKey === "cores"}
              onClick={() => handleSaveCoreThresholds()}
            >
              {savingKey === "cores"
                ? "Saving..."
                : savedKey === "cores"
                  ? "Saved ✓"
                  : "Save Core Limits"}
            </button>
          </div>
        </div>

        {!lm || lm.cpu_per_core.length === 0 ? (
          <div className="text-muted" style={{ fontSize: 13 }}>
            Waiting for per-core metrics from agent...
          </div>
        ) : (
          <div className="cores-grid">
            {lm.cpu_per_core.map((val, idx) => {
              const thresh = computer.core_thresholds[idx] ?? null;
              const breached = thresh !== null && val > thresh;
              return (
                <div
                  key={idx}
                  className={`core-tile ${breached ? "breached" : ""}`}
                >
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "baseline",
                      marginBottom: 6,
                    }}
                  >
                    <span style={{ fontSize: 12, fontWeight: 600 }}>Core {idx}</span>
                    <span className={`num ${breached ? "text-danger" : ""}`} style={{ fontSize: 15, fontWeight: 650 }}>
                      {val.toFixed(1)}%
                    </span>
                  </div>
                  <div className="progress-track" style={{ marginBottom: 8 }}>
                    <div
                      className={`progress-fill ${breached ? "danger" : ""}`}
                      style={{ width: `${Math.min(Math.max(val, 0), 100)}%` }}
                    />
                  </div>
                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
                    <span className="text-muted" style={{ fontSize: 11 }}>
                      Limit %
                    </span>
                    <input
                      className="input input-inline"
                      style={{ width: 64, padding: "3px 6px" }}
                      type="number"
                      min={0}
                      max={100}
                      step="1"
                      value={coreInputs[idx] ?? ""}
                      onChange={(e) => {
                        const copy = [...coreInputs];
                        copy[idx] = e.target.value;
                        setCoreInputs(copy);
                      }}
                      placeholder="Off"
                    />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Monitored Processes Table */}
      <div className="card" style={{ marginBottom: 20 }}>
        <div className="section-header">
          <div>
            <h2 className="section-title">Monitored Processes</h2>
            <div className="text-muted" style={{ fontSize: 12 }}>
              Task-Manager CPU scale (0–100% total capacity). Click a row to expand individual PIDs.
            </div>
          </div>
          <button
            className="btn btn-primary btn-sm"
            onClick={() => setShowAddProc(true)}
          >
            <Plus size={14} /> Add Process
          </button>
        </div>

        {computer.monitored_processes.length === 0 ? (
          <div className="empty-state">
            No processes selected yet. Click <strong>Add Process</strong> to pick from running processes or enter an executable name.
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th style={{ width: 28 }} />
                  <th>Process / Rule</th>
                  <th>State</th>
                  <th>CPU %</th>
                  <th>RAM</th>
                  <th>CPU Limit %</th>
                  <th>RAM Limit MB</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {computer.monitored_processes.map((proc) => {
                  const cpuBreached =
                    proc.running &&
                    proc.cpu_threshold_percent !== null &&
                    proc.cpu_percent > proc.cpu_threshold_percent;
                  const ramBreached =
                    proc.running &&
                    proc.ram_threshold_mb !== null &&
                    proc.ram_mb > proc.ram_threshold_mb;
                  const expanded = Boolean(expandedPids[proc.id]);
                  const draft = procDrafts[proc.id] ?? { cpu: "", ram: "" };

                  return (
                    <Fragment key={proc.id}>
                      <tr className={cpuBreached || ramBreached ? "row-breached" : ""}>
                        <td>
                          {proc.pids.length > 0 && (
                            <button
                              className="btn btn-sm"
                              style={{ padding: 3 }}
                              onClick={() =>
                                setExpandedPids((prev) => ({
                                  ...prev,
                                  [proc.id]: !prev[proc.id],
                                }))
                              }
                            >
                              {expanded ? (
                                <ChevronDown size={14} />
                              ) : (
                                <ChevronRight size={14} />
                              )}
                            </button>
                          )}
                        </td>
                        <td>
                          <div style={{ fontWeight: 600 }}>{proc.display_label}</div>
                          <div className="mono text-muted" style={{ fontSize: 11 }}>
                            {proc.match_type}: {proc.match_value}
                          </div>
                        </td>
                        <td>
                          {proc.running ? (
                            <span className="badge badge-ok">
                              Running ({proc.instance_count})
                            </span>
                          ) : (
                            <span className="badge badge-muted">Not Running</span>
                          )}
                        </td>
                        <td className={`num ${cpuBreached ? "text-danger" : ""}`}>
                          {proc.cpu_percent.toFixed(1)}%
                        </td>
                        <td className={`num ${ramBreached ? "text-danger" : ""}`}>
                          {proc.ram_mb.toFixed(1)} MB{" "}
                          <span className="text-muted">({proc.ram_percent.toFixed(1)}%)</span>
                        </td>
                        <td>
                          <input
                            className="input input-inline"
                            type="number"
                            min={0}
                            max={100}
                            step="0.5"
                            value={draft.cpu}
                            onChange={(e) =>
                              setProcDrafts((prev) => ({
                                ...prev,
                                [proc.id]: { ...draft, cpu: e.target.value },
                              }))
                            }
                            placeholder="Off"
                          />
                        </td>
                        <td>
                          <input
                            className="input input-inline"
                            type="number"
                            min={0}
                            step="1"
                            value={draft.ram}
                            onChange={(e) =>
                              setProcDrafts((prev) => ({
                                ...prev,
                                [proc.id]: { ...draft, ram: e.target.value },
                              }))
                            }
                            placeholder="Off"
                          />
                        </td>
                        <td>
                          <div style={{ display: "flex", gap: 6, justifyContent: "flex-end" }}>
                            <button
                              className={`btn btn-sm ${savedKey === `proc-${proc.id}` ? "btn-saved" : ""}`}
                              disabled={savingKey === `proc-${proc.id}`}
                              onClick={() => handleSaveProcessThresholds(proc)}
                            >
                              {savingKey === `proc-${proc.id}`
                                ? "Saving..."
                                : savedKey === `proc-${proc.id}`
                                  ? "Saved ✓"
                                  : "Save"}
                            </button>
                            <button
                              className="btn btn-danger btn-sm"
                              onClick={() => handleDeleteProcess(proc.id)}
                            >
                              <Trash2 size={13} />
                            </button>
                          </div>
                        </td>
                      </tr>
                      {expanded && proc.pids.length > 0 && (
                        <tr>
                          <td colSpan={8} style={{ background: "var(--bg)", padding: "8px 24px" }}>
                            <div className="text-muted" style={{ fontSize: 11, marginBottom: 6 }}>
                              Instance PID Breakdown ({proc.pids.length})
                            </div>
                            <table>
                              <thead>
                                <tr>
                                  <th>PID</th>
                                  <th>CPU %</th>
                                  <th>RAM</th>
                                  <th>Executable / Command</th>
                                </tr>
                              </thead>
                              <tbody>
                                {proc.pids.map((pidInfo) => (
                                  <tr key={pidInfo.pid}>
                                    <td className="mono">{pidInfo.pid}</td>
                                    <td className="num">{pidInfo.cpu_percent.toFixed(1)}%</td>
                                    <td className="num">{pidInfo.ram_mb.toFixed(1)} MB</td>
                                    <td className="mono text-muted" style={{ fontSize: 11 }}>
                                      {pidInfo.cmdline || pidInfo.exe || pidInfo.name}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Scoped Event History */}
      <div className="card">
        <div className="section-header">
          <h2 className="section-title">Recent Anomaly History ({computer.name})</h2>
          <Link to={`/events?computer_id=${computer.id}`} className="btn btn-sm">
            View Full History
          </Link>
        </div>
        <EventTable events={events} showComputerColumn={false} />
      </div>

      {showAddProc && (
        <AddProcessModal
          computerId={computer.id}
          onClose={() => setShowAddProc(false)}
          onAdded={() => onRefresh()}
        />
      )}
    </div>
  );
}
