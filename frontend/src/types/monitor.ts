/** Shared TypeScript interfaces mirroring Central Server REST and WebSocket payloads. */

export type AnomalyType =
  | "total_cpu"
  | "core_cpu"
  | "total_ram"
  | "process_cpu"
  | "process_ram";

export type AnomalyStatus = "active" | "resolved";
export type ConnectionStatus = "connected" | "disconnected" | "pending";
export type MatchType = "name" | "executable";

export interface ProcessPidDetail {
  pid: number;
  name: string;
  exe: string;
  cmdline: string;
  cpu_percent: number;
  ram_mb: number;
  ram_percent: number;
}

export interface MonitoredProcessView {
  id: number;
  computer_id: number;
  match_type: MatchType;
  match_value: string;
  display_label: string;
  cpu_threshold_percent: number | null;
  ram_threshold_mb: number | null;
  running: boolean;
  instance_count: number;
  cpu_percent: number;
  ram_mb: number;
  ram_percent: number;
  pids: ProcessPidDetail[];
}

export interface LiveMetrics {
  timestamp: string;
  cpu_total_percent: number;
  cpu_per_core: number[];
  ram_total_mb: number;
  ram_used_mb: number;
  ram_percent: number;
}

export interface ActiveAnomaly {
  id: number;
  metric_key: string;
  anomaly_type: AnomalyType;
  target_label: string;
  process_name: string | null;
  core_index: number | null;
  threshold_value: number;
  measured_value: number;
  peak_value: number;
  unit: string;
  started_at: string;
}

export interface ComputerView {
  id: number;
  name: string;
  host: string;
  port: number;
  poll_interval_sec: number;
  os_type: string | null;
  logical_cpu_count: number | null;
  total_ram_mb: number | null;
  total_cpu_threshold: number | null;
  ram_threshold_percent: number | null;
  core_thresholds: (number | null)[];
  status: ConnectionStatus;
  last_seen: string | null;
  last_error: string | null;
  live_metrics: LiveMetrics | null;
  monitored_processes: MonitoredProcessView[];
  active_anomalies: ActiveAnomaly[];
  created_at: string;
  updated_at: string;
}

export interface AnomalyEvent {
  id: number;
  computer_id: number;
  computer_name: string;
  metric_key: string;
  anomaly_type: AnomalyType;
  target_label: string;
  process_name: string | null;
  core_index: number | null;
  threshold_value: number;
  measured_value: number;
  peak_value: number;
  unit: string;
  started_at: string;
  ended_at: string | null;
  status: AnomalyStatus;
}

export interface EventListResponse {
  total: number;
  items: AnomalyEvent[];
}

export interface AvailableProcess {
  name: string;
  exe: string;
  instance_count: number;
  cpu_percent: number;
  ram_mb: number;
}

export interface ComputerCreatePayload {
  name: string;
  host: string;
  port: number;
  poll_interval_sec?: number;
  total_cpu_threshold?: number | null;
  ram_threshold_percent?: number | null;
}

export interface ComputerUpdatePayload {
  name?: string;
  host?: string;
  port?: number;
  poll_interval_sec?: number;
  total_cpu_threshold?: number | null;
  ram_threshold_percent?: number | null;
  core_thresholds?: (number | null)[];
}

export interface MonitoredProcessCreatePayload {
  match_type: MatchType;
  match_value: string;
  display_label?: string;
  cpu_threshold_percent?: number | null;
  ram_threshold_mb?: number | null;
}

export interface MonitoredProcessUpdatePayload {
  display_label?: string;
  cpu_threshold_percent?: number | null;
  ram_threshold_mb?: number | null;
}

export interface EventFilters {
  computer_id?: number;
  process_name?: string;
  anomaly_type?: AnomalyType;
  status?: AnomalyStatus;
  from_time?: string;
  to_time?: string;
  limit?: number;
  offset?: number;
}
