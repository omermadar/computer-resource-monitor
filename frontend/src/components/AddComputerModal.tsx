import { FormEvent, useState } from "react";
import { X } from "lucide-react";
import { api } from "../api/client";
import type { ComputerView } from "../types/monitor";

interface AddComputerModalProps {
  onClose: () => void;
  onCreated: (computer: ComputerView) => void;
}

/** Modal form for registering a new monitored host (Name, Agent IP:port, and default thresholds). */
export function AddComputerModal({ onClose, onCreated }: AddComputerModalProps) {
  const [name, setName] = useState("");
  const [host, setHost] = useState("127.0.0.1");
  const [port, setPort] = useState("8001");
  const [pollInterval, setPollInterval] = useState("2");
  const [cpuThresh, setCpuThresh] = useState("80");
  const [ramThresh, setRamThresh] = useState("80");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const created = await api.createComputer({
        name: name.trim(),
        host: host.trim(),
        port: Number(port),
        poll_interval_sec: Number(pollInterval),
        total_cpu_threshold: cpuThresh === "" ? null : Number(cpuThresh),
        ram_threshold_percent: ramThresh === "" ? null : Number(ramThresh),
      });
      onCreated(created);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add computer");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="section-header">
          <h3 className="section-title">Add Computer to Monitor</h3>
          <button className="btn btn-sm" onClick={onClose} type="button">
            <X size={15} />
          </button>
        </div>

        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div className="field">
            <label>Display Name</label>
            <input
              className="input"
              placeholder="e.g. Windows Laptop or Linux Node 1"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </div>

          <div className="form-grid">
            <div className="field">
              <label>Agent Host / LAN IP</label>
              <input
                className="input"
                placeholder="192.168.1.42"
                value={host}
                onChange={(e) => setHost(e.target.value)}
                required
              />
            </div>
            <div className="field">
              <label>Agent Port</label>
              <input
                className="input"
                type="number"
                min={1}
                max={65535}
                value={port}
                onChange={(e) => setPort(e.target.value)}
                required
              />
            </div>
          </div>

          <div className="form-grid">
            <div className="field">
              <label>Total CPU Threshold (%)</label>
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
              <label>Total RAM Threshold (%)</label>
              <input
                className="input"
                type="number"
                min={0}
                max={100}
                step="0.5"
                value={ramThresh}
                onChange={(e) => setRamThresh(e.target.value)}
                placeholder="Disabled"
              />
            </div>
          </div>

          <div className="field">
            <label>Poll Interval (seconds)</label>
            <input
              className="input"
              type="number"
              min={0.5}
              max={60}
              step="0.5"
              value={pollInterval}
              onChange={(e) => setPollInterval(e.target.value)}
              required
            />
          </div>

          {error && <div className="text-danger" style={{ fontSize: 13 }}>{error}</div>}

          <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, marginTop: 6 }}>
            <button className="btn" type="button" onClick={onClose}>
              Cancel
            </button>
            <button className="btn btn-primary" type="submit" disabled={submitting}>
              {submitting ? "Connecting..." : "Add Computer"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
