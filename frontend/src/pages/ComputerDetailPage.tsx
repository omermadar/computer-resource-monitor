import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertTriangle, ArrowLeft, Trash2 } from "lucide-react";
import { api } from "../api/client";
import type { SparkPoint } from "../api/useLiveMetrics";
import { AddProcessModal } from "../components/AddProcessModal";
import { CoreGridSection } from "../components/CoreGridSection";
import { EventTable } from "../components/EventTable";
import { MonitoredProcessesSection } from "../components/MonitoredProcessesSection";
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
  const [procDrafts, setProcDrafts] = useState<
    Record<number, { cpu: string; ram: string }>
  >({});

  const [showAddProc, setShowAddProc] = useState(false);
  const [events, setEvents] = useState<AnomalyEvent[]>([]);
  const [savingMsg, setSavingMsg] = useState<string | null>(null);
  const [savingKey, setSavingKey] = useState<string | null>(null);
  const [savedKey, setSavedKey] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const timersRef = useRef<number[]>([]);

  const scheduleTimeout = useCallback((fn: () => void, ms: number) => {
    const timerId = window.setTimeout(fn, ms);
    timersRef.current.push(timerId);
  }, []);

  useEffect(() => {
    return () => {
      timersRef.current.forEach((t) => window.clearTimeout(t));
      timersRef.current = [];
    };
  }, []);

  const loadScopedEvents = useCallback(async () => {
    if (!Number.isFinite(computerId)) return;
    try {
      const res = await api.listEvents({ computer_id: computerId, limit: 20 });
      setEvents(res.items);
    } catch {
      // ignore transient event polling failures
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
  }, [computer?.id, computer?.total_cpu_threshold, computer?.ram_threshold_percent]);

  useEffect(() => {
    if (!computer) return;
    setCoreInputs(computer.core_thresholds.map((v) => (v === null ? "" : String(v))));
  }, [computer?.id, computer?.core_thresholds.join(",")]);

  useEffect(() => {
    if (!computer) return;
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
    computer?.monitored_processes
      .map((p) => `${p.id}:${p.cpu_threshold_percent}:${p.ram_threshold_mb}`)
      .join(","),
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

  const flashSaved = (msg: string, key: string) => {
    setSavingMsg(msg);
    setSavedKey(key);
    scheduleTimeout(() => setSavingMsg(null), 1800);
    scheduleTimeout(() => setSavedKey((curr) => (curr === key ? null : curr)), 1800);
  };

  const runSave = async (key: string, action: () => Promise<void>, msg: string) => {
    setSavingKey(key);
    setErrorMsg(null);
    try {
      await action();
      onRefresh();
      await loadScopedEvents();
      flashSaved(msg, key);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to save changes");
    } finally {
      setSavingKey((curr) => (curr === key ? null : curr));
    }
  };

  const handleSaveSystemThresholds = (key: string) =>
    runSave(
      key,
      () =>
        api
          .updateComputer(computer.id, {
            total_cpu_threshold: parseOptionalNumber(cpuThreshInput),
            ram_threshold_percent: parseOptionalNumber(ramThreshInput),
          })
          .then(() => undefined),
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
      () =>
        api
          .updateMonitoredProcess(computer.id, proc.id, {
            cpu_threshold_percent: parseOptionalNumber(draft.cpu),
            ram_threshold_mb: parseOptionalNumber(draft.ram),
          })
          .then(() => undefined),
      `Updated ${proc.display_label}`
    );
  };

  const handleDeleteProcess = async (procId: number) => {
    setErrorMsg(null);
    try {
      await api.deleteMonitoredProcess(computer.id, procId);
      onRefresh();
      await loadScopedEvents();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to remove process");
    }
  };

  const handleDeleteComputer = async () => {
    if (!window.confirm(`Remove "${computer.name}" and its event history?`)) {
      return;
    }
    setErrorMsg(null);
    try {
      await api.deleteComputer(computer.id);
      onRefresh();
      navigate("/");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to remove computer");
    }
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

      {errorMsg && (
        <div className="alert-banner">
          <div className="text-danger" style={{ fontSize: 13 }}>
            {errorMsg}
          </div>
        </div>
      )}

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

      <CoreGridSection
        cpuPerCore={lm?.cpu_per_core ?? []}
        coreThresholds={computer.core_thresholds}
        coreInputs={coreInputs}
        onCoreInputChange={(idx, val) => {
          const copy = [...coreInputs];
          copy[idx] = val;
          setCoreInputs(copy);
        }}
        applyAllCore={applyAllCore}
        onApplyAllCoreChange={setApplyAllCore}
        savingKey={savingKey}
        savedKey={savedKey}
        onApplyAll={handleApplyAllCores}
        onSaveCores={() => handleSaveCoreThresholds()}
      />

      <MonitoredProcessesSection
        processes={computer.monitored_processes}
        procDrafts={procDrafts}
        onDraftChange={(procId, field, value) =>
          setProcDrafts((prev) => ({
            ...prev,
            [procId]: {
              ...(prev[procId] ?? { cpu: "", ram: "" }),
              [field]: value,
            },
          }))
        }
        savingKey={savingKey}
        savedKey={savedKey}
        onSaveProcess={handleSaveProcessThresholds}
        onDeleteProcess={handleDeleteProcess}
        onOpenAddModal={() => setShowAddProc(true)}
      />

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
