interface CoreGridSectionProps {
  cpuPerCore: number[];
  coreThresholds: (number | null)[];
  coreInputs: string[];
  onCoreInputChange: (index: number, value: string) => void;
  applyAllCore: string;
  onApplyAllCoreChange: (value: string) => void;
  savingKey: string | null;
  savedKey: string | null;
  onApplyAll: () => void;
  onSaveCores: () => void;
}

/** Per-logical-CPU utilization grid with individual and bulk threshold controls. */
export function CoreGridSection({
  cpuPerCore,
  coreThresholds,
  coreInputs,
  onCoreInputChange,
  applyAllCore,
  onApplyAllCoreChange,
  savingKey,
  savedKey,
  onApplyAll,
  onSaveCores,
}: CoreGridSectionProps) {
  return (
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
            onChange={(e) => onApplyAllCoreChange(e.target.value)}
          />
          <button
            className={`btn btn-sm ${savedKey === "apply-all" ? "btn-saved" : ""}`}
            disabled={savingKey === "apply-all"}
            onClick={onApplyAll}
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
            onClick={onSaveCores}
          >
            {savingKey === "cores"
              ? "Saving..."
              : savedKey === "cores"
                ? "Saved ✓"
                : "Save Core Limits"}
          </button>
        </div>
      </div>

      {cpuPerCore.length === 0 ? (
        <div className="text-muted" style={{ fontSize: 13 }}>
          Waiting for per-core metrics from agent...
        </div>
      ) : (
        <div className="cores-grid">
          {cpuPerCore.map((val, idx) => {
            const thresh = coreThresholds[idx] ?? null;
            const breached = thresh !== null && val > thresh;
            return (
              <div key={idx} className={`core-tile ${breached ? "breached" : ""}`}>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "baseline",
                    marginBottom: 6,
                  }}
                >
                  <span style={{ fontSize: 12, fontWeight: 600 }}>Core {idx}</span>
                  <span
                    className={`num ${breached ? "text-danger" : ""}`}
                    style={{ fontSize: 15, fontWeight: 650 }}
                  >
                    {val.toFixed(1)}%
                  </span>
                </div>
                <div className="progress-track" style={{ marginBottom: 8 }}>
                  <div
                    className={`progress-fill ${breached ? "danger" : ""}`}
                    style={{ width: `${Math.min(Math.max(val, 0), 100)}%` }}
                  />
                </div>
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 6,
                  }}
                >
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
                    onChange={(e) => onCoreInputChange(idx, e.target.value)}
                    placeholder="Off"
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
