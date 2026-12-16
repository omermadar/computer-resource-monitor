import { FormEvent, useEffect, useMemo, useState } from "react";
import { RefreshCw, X } from "lucide-react";
import { api } from "../api/client";
import type { AvailableProcess, MatchType, MonitoredProcessView } from "../types/monitor";

interface AddProcessModalProps {
  computerId: number;
  onClose: () => void;
  onAdded: (proc: MonitoredProcessView) => void;
}

/** Modal to add a monitored process via the live Agent process picker or manual name/executable rule. */
export function AddProcessModal({
  computerId,
  onClose,
  onAdded,
}: AddProcessModalProps) {
  const [mode, setMode] = useState<"picker" | "manual">("picker");
  const [available, setAvailable] = useState<AvailableProcess[]>([]);
  const [loadingList, setLoadingList] = useState(false);
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<AvailableProcess | null>(null);

  const [matchType, setMatchType] = useState<MatchType>("name");
  const [matchValue, setMatchValue] = useState("");
  const [cpuThresh, setCpuThresh] = useState("50");
  const [ramThresh, setRamThresh] = useState("500");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchRunning = async () => {
    setLoadingList(true);
    setError(null);
    try {
      const list = await api.getAvailableProcesses(computerId);
      setAvailable(list);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Agent unreachable — switch to Manual Entry."
      );
    } finally {
      setLoadingList(false);
    }
  };

  useEffect(() => {
    fetchRunning();
  }, [computerId]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return available;
    return available.filter(
      (p) =>
        p.name.toLowerCase().includes(q) || p.exe.toLowerCase().includes(q)
    );
  }, [available, search]);

  const handleSelectProcess = (proc: AvailableProcess) => {
    setSelected(proc);
    setMatchType("name");
    setMatchValue(proc.name);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const target = matchValue.trim();
    if (!target) {
      setError("Select a process or enter a process name / executable.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const created = await api.addMonitoredProcess(computerId, {
        match_type: matchType,
        match_value: target,
        cpu_threshold_percent: cpuThresh === "" ? null : Number(cpuThresh),
        ram_threshold_mb: ramThresh === "" ? null : Number(ramThresh),
      });
      onAdded(created);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add process");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="section-header">
          <h3 className="section-title">Monitor Process</h3>
          <button className="btn btn-sm" type="button" onClick={onClose}>
            <X size={15} />
          </button>
        </div>

        <div style={{ display: "flex", gap: 8, marginBottom: 14 }}>
          <button
            type="button"
            className={`btn btn-sm ${mode === "picker" ? "btn-primary" : ""}`}
            onClick={() => setMode("picker")}
          >
            Pick Running Process
          </button>
          <button
            type="button"
            className={`btn btn-sm ${mode === "manual" ? "btn-primary" : ""}`}
            onClick={() => setMode("manual")}
          >
            Manual Name / Executable
          </button>
        </div>

        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          {mode === "picker" ? (
            <>
              <div style={{ display: "flex", gap: 8 }}>
                <input
                  className="input"
                  placeholder="Search process name or path..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={fetchRunning}
                  disabled={loadingList}
                >
                  <RefreshCw size={14} />
                </button>
              </div>

              <div
                style={{
                  maxHeight: 200,
                  overflowY: "auto",
                  border: "1px solid var(--border)",
                  borderRadius: 8,
                  background: "var(--bg)",
                }}
              >
                {loadingList ? (
                  <div className="text-muted" style={{ padding: 14, fontSize: 13 }}>
                    Loading processes from agent...
                  </div>
                ) : filtered.length === 0 ? (
                  <div className="text-muted" style={{ padding: 14, fontSize: 13 }}>
                    No matching processes found.
                  </div>
                ) : (
                  filtered.slice(0, 60).map((p) => {
                    const isSelected = selected?.name === p.name && matchValue === p.name;
                    return (
                      <div
                        key={p.name}
                        onClick={() => handleSelectProcess(p)}
                        style={{
                          padding: "8px 12px",
                          cursor: "pointer",
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                          borderBottom: "1px solid var(--border-subtle)",
                          background: isSelected ? "var(--surface-elevated)" : "transparent",
                        }}
                      >
                        <div>
                          <div style={{ fontSize: 13, fontWeight: 500 }}>
                            {p.name}{" "}
                            <span className="text-muted" style={{ fontSize: 11 }}>
                              ({p.instance_count}x)
                            </span>
                          </div>
                          {p.exe && (
                            <div className="mono text-muted" style={{ fontSize: 11 }}>
                              {p.exe}
                            </div>
                          )}
                        </div>
                        <div className="num text-muted" style={{ fontSize: 12 }}>
                          {p.cpu_percent.toFixed(1)}% · {p.ram_mb.toFixed(0)} MB
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            </>
          ) : (
            <div className="form-grid">
              <div className="field">
                <label>Match By</label>
                <select
                  className="select"
                  value={matchType}
                  onChange={(e) => setMatchType(e.target.value as MatchType)}
                >
                  <option value="name">Process Name</option>
                  <option value="executable">Executable File / Path</option>
                </select>
              </div>
              <div className="field">
                <label>Name or Executable Path</label>
                <input
                  className="input"
                  placeholder={matchType === "name" ? "python3 or chrome.exe" : "/usr/bin/python3"}
                  value={matchValue}
                  onChange={(e) => setMatchValue(e.target.value)}
                />
              </div>
            </div>
          )}

          <div className="form-grid">
            <div className="field">
              <label>CPU Threshold (% total capacity)</label>
              <input
                className="input"
                type="number"
                min={0}
                max={100}
                step="0.5"
                value={cpuThresh}
                onChange={(e) => setCpuThresh(e.target.value)}
                placeholder="Disabled"
              />
            </div>
            <div className="field">
              <label>RAM Threshold (MB)</label>
              <input
                className="input"
                type="number"
                min={0}
                step="1"
                value={ramThresh}
                onChange={(e) => setRamThresh(e.target.value)}
                placeholder="Disabled"
              />
            </div>
          </div>

          {error && <div className="text-danger" style={{ fontSize: 13 }}>{error}</div>}

          <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
            <button className="btn" type="button" onClick={onClose}>
              Cancel
            </button>
            <button className="btn btn-primary" type="submit" disabled={submitting}>
              {submitting ? "Adding..." : "Add Process"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
