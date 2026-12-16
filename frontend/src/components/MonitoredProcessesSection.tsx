import { Fragment, useState } from "react";
import { ChevronDown, ChevronRight, Plus, Trash2 } from "lucide-react";
import type { MonitoredProcessView } from "../types/monitor";

interface MonitoredProcessesSectionProps {
  processes: MonitoredProcessView[];
  procDrafts: Record<number, { cpu: string; ram: string }>;
  onDraftChange: (procId: number, field: "cpu" | "ram", value: string) => void;
  savingKey: string | null;
  savedKey: string | null;
  onSaveProcess: (proc: MonitoredProcessView) => void;
  onDeleteProcess: (procId: number) => void;
  onOpenAddModal: () => void;
}

/** Monitored processes table with inline thresholds, save feedback, and expandable PID rows. */
export function MonitoredProcessesSection({
  processes,
  procDrafts,
  onDraftChange,
  savingKey,
  savedKey,
  onSaveProcess,
  onDeleteProcess,
  onOpenAddModal,
}: MonitoredProcessesSectionProps) {
  const [expandedPids, setExpandedPids] = useState<Record<number, boolean>>({});

  return (
    <div className="card" style={{ marginBottom: 20 }}>
      <div className="section-header">
        <div>
          <h2 className="section-title">Monitored Processes</h2>
          <div className="text-muted" style={{ fontSize: 12 }}>
            Task-Manager CPU scale (0–100% total capacity). Click a row to expand individual PIDs.
          </div>
        </div>
        <button className="btn btn-primary btn-sm" onClick={onOpenAddModal}>
          <Plus size={14} /> Add Process
        </button>
      </div>

      {processes.length === 0 ? (
        <div className="empty-state">
          No processes selected yet. Click <strong>Add Process</strong> to pick from running
          processes or enter an executable name.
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
              {processes.map((proc) => {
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
                const rowKey = `proc-${proc.id}`;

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
                            {expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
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
                          onChange={(e) => onDraftChange(proc.id, "cpu", e.target.value)}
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
                          onChange={(e) => onDraftChange(proc.id, "ram", e.target.value)}
                          placeholder="Off"
                        />
                      </td>
                      <td>
                        <div style={{ display: "flex", gap: 6, justifyContent: "flex-end" }}>
                          <button
                            className={`btn btn-sm ${savedKey === rowKey ? "btn-saved" : ""}`}
                            disabled={savingKey === rowKey}
                            onClick={() => onSaveProcess(proc)}
                          >
                            {savingKey === rowKey
                              ? "Saving..."
                              : savedKey === rowKey
                                ? "Saved ✓"
                                : "Save"}
                          </button>
                          <button
                            className="btn btn-danger btn-sm"
                            onClick={() => onDeleteProcess(proc.id)}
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
  );
}
