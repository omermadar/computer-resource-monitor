/** Typed REST client for Central Server computer, process, and event endpoints. */

import type {
  AvailableProcess,
  ComputerCreatePayload,
  ComputerUpdatePayload,
  ComputerView,
  EventFilters,
  EventListResponse,
  MonitoredProcessCreatePayload,
  MonitoredProcessUpdatePayload,
  MonitoredProcessView,
} from "../types/monitor";

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) message = String(body.detail);
    } catch {
      // ignore JSON parse failure
    }
    throw new Error(message);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  listComputers: () => request<ComputerView[]>("/api/computers"),

  getComputer: (id: number) => request<ComputerView>(`/api/computers/${id}`),

  createComputer: (payload: ComputerCreatePayload) =>
    request<ComputerView>("/api/computers", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateComputer: (id: number, payload: ComputerUpdatePayload) =>
    request<ComputerView>(`/api/computers/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteComputer: (id: number) =>
    request<void>(`/api/computers/${id}`, { method: "DELETE" }),

  getAvailableProcesses: (computerId: number) =>
    request<AvailableProcess[]>(`/api/computers/${computerId}/available-processes`),

  addMonitoredProcess: (
    computerId: number,
    payload: MonitoredProcessCreatePayload
  ) =>
    request<MonitoredProcessView>(`/api/computers/${computerId}/processes`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateMonitoredProcess: (
    computerId: number,
    procId: number,
    payload: MonitoredProcessUpdatePayload
  ) =>
    request<MonitoredProcessView>(
      `/api/computers/${computerId}/processes/${procId}`,
      {
        method: "PUT",
        body: JSON.stringify(payload),
      }
    ),

  deleteMonitoredProcess: (computerId: number, procId: number) =>
    request<void>(`/api/computers/${computerId}/processes/${procId}`, {
      method: "DELETE",
    }),

  listEvents: (filters: EventFilters = {}) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") {
        params.set(k, String(v));
      }
    });
    const qs = params.toString();
    return request<EventListResponse>(`/api/events${qs ? `?${qs}` : ""}`);
  },
};
