import type { ConnectionStatus } from "../types/monitor";

/** Connection status pill (Connected / Disconnected / Connecting). */
export function StatusBadge({ status }: { status: ConnectionStatus }) {
  if (status === "connected") {
    return <span className="badge badge-ok">Connected</span>;
  }
  if (status === "disconnected") {
    return <span className="badge badge-danger">Disconnected</span>;
  }
  return <span className="badge badge-warn">Connecting</span>;
}

/** Operating system indicator badge (LINUX, WINDOWS, DARWIN). */
export function OsBadge({ osType }: { osType: string | null }) {
  const label = osType ? osType.toUpperCase() : "UNKNOWN";
  return <span className="badge badge-muted">{label}</span>;
}
