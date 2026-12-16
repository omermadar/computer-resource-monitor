interface SparklineProps {
  values: number[];
  color?: string;
  threshold?: number | null;
  height?: number;
}

/** Lightweight SVG rolling time-series sparkline with an optional dashed threshold line. */
export function Sparkline({
  values,
  color = "#3b82f6",
  threshold,
  height = 48,
}: SparklineProps) {
  const width = 280;
  if (values.length < 2) {
    return (
      <svg width="100%" height={height} viewBox={`0 0 ${width} ${height}`}>
        <line
          x1="0"
          y1={height - 2}
          x2={width}
          y2={height - 2}
          stroke="#232d40"
          strokeWidth="1"
        />
      </svg>
    );
  }

  const pts = values
    .map((v, idx) => {
      const x = (idx / Math.max(values.length - 1, 1)) * width;
      const clamped = Math.min(Math.max(v, 0), 100);
      const y = height - 4 - (clamped / 100) * (height - 8);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");

  const threshY =
    threshold !== null && threshold !== undefined
      ? height - 4 - (Math.min(Math.max(threshold, 0), 100) / 100) * (height - 8)
      : null;

  return (
    <svg
      width="100%"
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="none"
    >
      {threshY !== null && (
        <line
          x1="0"
          y1={threshY}
          x2={width}
          y2={threshY}
          stroke="rgba(239, 68, 68, 0.5)"
          strokeDasharray="4 4"
          strokeWidth="1"
        />
      )}
      <polyline
        fill="none"
        stroke={color}
        strokeWidth="2"
        strokeLinejoin="round"
        strokeLinecap="round"
        points={pts}
      />
    </svg>
  );
}
