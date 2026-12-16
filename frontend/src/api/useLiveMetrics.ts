import { useCallback, useEffect, useRef, useState } from "react";
import type { ComputerView } from "../types/monitor";
import { api } from "./client";

export interface SparkPoint {
  timestamp: string;
  cpu: number;
  ram: number;
}

const MAX_HISTORY_POINTS = 60;

/** Auto-reconnecting WebSocket hook maintaining live computer telemetry and rolling sparklines. */
export function useLiveMetrics() {
  const [computers, setComputers] = useState<ComputerView[]>([]);
  const [history, setHistory] = useState<Record<number, SparkPoint[]>>({});
  const [wsConnected, setWsConnected] = useState(false);
  const [loading, setLoading] = useState(true);
  const retryTimer = useRef<number | null>(null);

  const appendHistory = useCallback((items: ComputerView[]) => {
    setHistory((prev) => {
      const next = { ...prev };
      for (const comp of items) {
        if (!comp.live_metrics) continue;
        const series = next[comp.id] ?? [];
        const ts = comp.live_metrics.timestamp;
        if (series.length > 0 && series[series.length - 1].timestamp === ts) {
          continue;
        }
        const point: SparkPoint = {
          timestamp: ts,
          cpu: comp.live_metrics.cpu_total_percent,
          ram: comp.live_metrics.ram_percent,
        };
        next[comp.id] = [...series.slice(-(MAX_HISTORY_POINTS - 1)), point];
      }
      return next;
    });
  }, []);

  const refreshViaRest = useCallback(async () => {
    try {
      const list = await api.listComputers();
      setComputers(list);
      appendHistory(list);
    } finally {
      setLoading(false);
    }
  }, [appendHistory]);

  useEffect(() => {
    let active = true;
    let ws: WebSocket | null = null;

    refreshViaRest();

    const connect = () => {
      if (!active) return;
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      ws = new WebSocket(`${proto}//${window.location.host}/ws/live`);

      ws.onopen = () => {
        if (active) setWsConnected(true);
      };

      ws.onmessage = (event) => {
        if (!active) return;
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === "snapshot" && Array.isArray(msg.computers)) {
            const list = msg.computers as ComputerView[];
            setComputers(list);
            appendHistory(list);
            setLoading(false);
          } else if (msg.type === "computer_update" && msg.computer) {
            const updated = msg.computer as ComputerView;
            setComputers((prev) => {
              const idx = prev.findIndex((c) => c.id === updated.id);
              if (idx === -1) return [...prev, updated];
              const copy = [...prev];
              copy[idx] = updated;
              return copy;
            });
            appendHistory([updated]);
          } else if (msg.type === "computer_deleted") {
            const removedId = Number(msg.computer_id);
            setComputers((prev) => prev.filter((c) => c.id !== removedId));
            setHistory((prev) => {
              if (!(removedId in prev)) return prev;
              const { [removedId]: _removed, ...rest } = prev;
              return rest;
            });
          }
        } catch {
          // ignore malformed frames
        }
      };

      ws.onclose = () => {
        if (!active) return;
        setWsConnected(false);
        retryTimer.current = window.setTimeout(connect, 2000);
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    return () => {
      active = false;
      if (retryTimer.current !== null) {
        window.clearTimeout(retryTimer.current);
      }
      ws?.close();
    };
  }, [appendHistory, refreshViaRest]);

  return {
    computers,
    history,
    wsConnected,
    loading,
    refresh: refreshViaRest,
  };
}
