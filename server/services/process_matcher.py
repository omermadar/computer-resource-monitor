"""OS-aware process matching and multi-PID resource aggregation."""

from __future__ import annotations

from typing import Any

from server.db.repository import MonitoredProcessRecord
from server.models import MonitoredProcessView, ProcessPidDetail


def _normalize_str(value: str, case_insensitive: bool) -> str:
    return value.lower() if case_insensitive else value


def _exe_matches(proc_exe: str, rule_value: str, os_type: str | None) -> bool:
    if not proc_exe or not rule_value:
        return False
    is_win = (os_type or "").lower() == "windows"
    norm_exe = proc_exe.replace("\\", "/")
    norm_rule = rule_value.replace("\\", "/")

    if is_win:
        norm_exe = norm_exe.lower()
        norm_rule = norm_rule.lower()

    if "/" in norm_rule:
        return norm_exe == norm_rule

    # Rule is an executable basename (e.g., "chrome.exe" or "python3")
    basename = norm_exe.rsplit("/", 1)[-1]
    return basename == norm_rule


def _name_matches(proc_name: str, rule_value: str, os_type: str | None) -> bool:
    if not proc_name or not rule_value:
        return False
    is_win = (os_type or "").lower() == "windows"
    return _normalize_str(proc_name, is_win) == _normalize_str(rule_value, is_win)


def match_and_aggregate(
    processes: list[dict[str, Any]],
    rules: list[MonitoredProcessRecord],
    os_type: str | None,
) -> list[MonitoredProcessView]:
    """Match running processes against rules and aggregate CPU/RAM per rule in O(P)."""
    results: list[MonitoredProcessView] = []
    for rule in rules:
        matched_pids: list[ProcessPidDetail] = []
        total_cpu = 0.0
        total_ram_mb = 0.0
        total_ram_pct = 0.0

        for proc in processes:
            if rule.match_type == "name":
                hit = _name_matches(str(proc.get("name", "")), rule.match_value, os_type)
            else:
                hit = _exe_matches(str(proc.get("exe", "")), rule.match_value, os_type)

            if not hit:
                continue

            cpu = float(proc.get("cpu_percent", 0.0))
            ram_mb = float(proc.get("ram_mb", 0.0))
            ram_pct = float(proc.get("ram_percent", 0.0))
            total_cpu += cpu
            total_ram_mb += ram_mb
            total_ram_pct += ram_pct
            matched_pids.append(
                ProcessPidDetail(
                    pid=int(proc["pid"]),
                    name=str(proc.get("name", "")),
                    exe=str(proc.get("exe", "")),
                    cmdline=str(proc.get("cmdline", "")),
                    cpu_percent=round(cpu, 2),
                    ram_mb=round(ram_mb, 2),
                    ram_percent=round(ram_pct, 2),
                )
            )

        matched_pids.sort(key=lambda p: (p.cpu_percent, p.ram_mb), reverse=True)
        results.append(
            MonitoredProcessView(
                id=rule.id,
                computer_id=rule.computer_id,
                match_type=rule.match_type,  # type: ignore[arg-type]
                match_value=rule.match_value,
                display_label=rule.display_label,
                cpu_threshold_percent=rule.cpu_threshold_percent,
                ram_threshold_mb=rule.ram_threshold_mb,
                running=len(matched_pids) > 0,
                instance_count=len(matched_pids),
                cpu_percent=round(min(total_cpu, 100.0), 2),
                ram_mb=round(total_ram_mb, 2),
                ram_percent=round(total_ram_pct, 2),
                pids=matched_pids,
            )
        )
    return results
