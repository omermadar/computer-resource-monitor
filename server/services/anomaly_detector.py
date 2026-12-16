"""Edge-triggered anomaly episode detector preventing duplicate alert storms."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from server.db.repository import ComputerRecord, Repository, utc_now_iso
from server.models import ActiveAnomaly, LiveMetrics, MonitoredProcessView


@dataclass(frozen=True)
class _MetricCheck:
    metric_key: str
    anomaly_type: str
    target_label: str
    process_name: str | None
    core_index: int | None
    measured: float
    threshold: float | None
    unit: str
    is_eligible: bool = True


class AnomalyDetector:
    """Tracks active breach episodes in memory backed by SQLite persistence."""

    def __init__(self, repo: Repository) -> None:
        self.repo = repo
        self._active: dict[tuple[int, str], ActiveAnomaly] = {}

    def load_active_episodes(self) -> None:
        """Hydrate in-memory active episodes from SQLite so restarts never duplicate alerts."""
        self._active.clear()
        for computer_id, anomaly in self.repo.load_active_episodes():
            self._active[(computer_id, anomaly.metric_key)] = anomaly

    def get_active_for_computer(self, computer_id: int) -> list[ActiveAnomaly]:
        """Return currently open anomalies for a computer sorted by start time."""
        items = [
            anom for (cid, _), anom in self._active.items() if cid == computer_id
        ]
        items.sort(key=lambda a: a.started_at)
        return items

    def evaluate(
        self,
        computer: ComputerRecord,
        metrics: LiveMetrics,
        processes: list[MonitoredProcessView],
        now_iso: str | None = None,
    ) -> list[ActiveAnomaly]:
        """Evaluate all thresholds for a poll sample and persist edge-triggered episode transitions."""
        now = now_iso or utc_now_iso()
        checks = self._build_checks(computer, metrics, processes)
        seen_keys: set[str] = set()

        for chk in checks:
            seen_keys.add(chk.metric_key)
            state_key = (computer.id, chk.metric_key)
            active = self._active.get(state_key)

            breached = (
                chk.is_eligible
                and chk.threshold is not None
                and chk.measured > chk.threshold
            )

            if breached and chk.threshold is not None:
                if active is None:
                    created = self.repo.open_episode(
                        computer_id=computer.id,
                        computer_name=computer.name,
                        metric_key=chk.metric_key,
                        anomaly_type=chk.anomaly_type,
                        target_label=chk.target_label,
                        process_name=chk.process_name,
                        core_index=chk.core_index,
                        threshold_value=chk.threshold,
                        measured_value=chk.measured,
                        unit=chk.unit,
                        started_at=now,
                    )
                    self._active[state_key] = created
                else:
                    new_peak = max(active.peak_value, chk.measured)
                    if new_peak > active.peak_value:
                        self.repo.update_episode_peak(active.id, new_peak)
                    self._active[state_key] = active.model_copy(
                        update={
                            "measured_value": chk.measured,
                            "peak_value": new_peak,
                            "threshold_value": chk.threshold,
                        }
                    )
            elif active is not None:
                self.repo.resolve_episode(active.id, now)
                self._active.pop(state_key, None)

        # Resolve any lingering episodes for removed rules/cores on this computer.
        self._resolve_stale_keys(computer.id, seen_keys, now)
        return self.get_active_for_computer(computer.id)

    def resolve_all_for_computer(self, computer_id: int, now_iso: str | None = None) -> None:
        now = now_iso or utc_now_iso()
        keys = [k for k in self._active if k[0] == computer_id]
        for key in keys:
            anom = self._active.pop(key)
            self.repo.resolve_episode(anom.id, now)

    def resolve_for_process(self, computer_id: int, proc_id: int, now_iso: str | None = None) -> None:
        now = now_iso or utc_now_iso()
        for metric_key in (f"process_cpu:{proc_id}", f"process_ram:{proc_id}"):
            anom = self._active.pop((computer_id, metric_key), None)
            if anom is not None:
                self.repo.resolve_episode(anom.id, now)

    def _resolve_stale_keys(self, computer_id: int, active_keys: Iterable[str], now: str) -> None:
        keep = set(active_keys)
        stale = [k for k in self._active if k[0] == computer_id and k[1] not in keep]
        for key in stale:
            anom = self._active.pop(key)
            self.repo.resolve_episode(anom.id, now)

    @staticmethod
    def _build_checks(
        computer: ComputerRecord,
        metrics: LiveMetrics,
        processes: list[MonitoredProcessView],
    ) -> list[_MetricCheck]:
        checks: list[_MetricCheck] = [
            _MetricCheck(
                metric_key="total_cpu",
                anomaly_type="total_cpu",
                target_label="Total CPU",
                process_name=None,
                core_index=None,
                measured=metrics.cpu_total_percent,
                threshold=computer.total_cpu_threshold,
                unit="%",
            ),
            _MetricCheck(
                metric_key="total_ram",
                anomaly_type="total_ram",
                target_label="Total RAM",
                process_name=None,
                core_index=None,
                measured=metrics.ram_percent,
                threshold=computer.ram_threshold_percent,
                unit="%",
            ),
        ]

        for idx, core_val in enumerate(metrics.cpu_per_core):
            core_thresh = (
                computer.core_thresholds[idx]
                if idx < len(computer.core_thresholds)
                else None
            )
            checks.append(
                _MetricCheck(
                    metric_key=f"core_cpu:{idx}",
                    anomaly_type="core_cpu",
                    target_label=f"Core {idx}",
                    process_name=None,
                    core_index=idx,
                    measured=core_val,
                    threshold=core_thresh,
                    unit="%",
                )
            )

        for proc in processes:
            checks.append(
                _MetricCheck(
                    metric_key=f"process_cpu:{proc.id}",
                    anomaly_type="process_cpu",
                    target_label=f"{proc.display_label} (CPU)",
                    process_name=proc.display_label,
                    core_index=None,
                    measured=proc.cpu_percent,
                    threshold=proc.cpu_threshold_percent,
                    unit="%",
                    is_eligible=proc.running,
                )
            )
            checks.append(
                _MetricCheck(
                    metric_key=f"process_ram:{proc.id}",
                    anomaly_type="process_ram",
                    target_label=f"{proc.display_label} (RAM)",
                    process_name=proc.display_label,
                    core_index=None,
                    measured=proc.ram_mb,
                    threshold=proc.ram_threshold_mb,
                    unit="MB",
                    is_eligible=proc.running,
                )
            )

        return checks
