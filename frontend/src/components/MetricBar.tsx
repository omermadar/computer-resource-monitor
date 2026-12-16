interface MetricBarProps {
  label: string;
  value: number;
  threshold?: number | null;
  unit?: string;
  sublabel?: string;
}

/** Horizontal utilization bar highlighting near-limit (amber) and breached (red) metrics. */
export function MetricBar({
  label,
  value,
  threshold,
  unit = "%",
  sublabel,
}: MetricBarProps) {
  const breached = threshold !== null && threshold !== undefined && value > threshold;
  const near =
    !breached &&
    threshold !== null &&
    threshold !== undefined &&
    value >= threshold * 0.85;

  const pctWidth = Math.min(Math.max(unit === "%" ? value : 100, 0), 100);
  const fillClass = breached
    ? "progress-fill danger"
    : near
      ? "progress-fill warn"
      : "progress-fill";

  return (
    <div className="metric-block">
      <div className="metric-row">
        <span className={breached ? "text-danger" : ""}>
          {label}
          {sublabel && <span className="text-muted"> · {sublabel}</span>}
        </span>
        <span className={`num ${breached ? "text-danger" : ""}`}>
          {value.toFixed(1)}
          {unit}
          {threshold !== null && threshold !== undefined && (
            <span className="text-muted"> / {threshold}{unit}</span>
          )}
        </span>
      </div>
      <div className="progress-track">
        <div className={fillClass} style={{ width: `${pctWidth}%` }} />
      </div>
    </div>
  );
}
