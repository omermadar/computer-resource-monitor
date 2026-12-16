"""Unit tests for OS-aware process matching and multi-PID aggregation."""

from __future__ import annotations

from server.db.repository import MonitoredProcessRecord
from server.services.process_matcher import match_and_aggregate


def _rule(
    rule_id: int,
    match_type: str,
    match_value: str,
    display_label: str = "",
) -> MonitoredProcessRecord:
    return MonitoredProcessRecord(
        id=rule_id,
        computer_id=1,
        match_type=match_type,
        match_value=match_value,
        display_label=display_label or match_value,
        cpu_threshold_percent=20.0,
        ram_threshold_mb=500.0,
        created_at="2026-01-01T00:00:00+00:00",
    )


def test_windows_case_insensitive_multi_pid_aggregation() -> None:
    procs = [
        {
            "pid": 1001,
            "name": "Chrome.exe",
            "exe": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            "cmdline": "chrome.exe --type=renderer",
            "cpu_percent": 6.5,
            "ram_mb": 180.25,
            "ram_percent": 1.1,
        },
        {
            "pid": 1002,
            "name": "chrome.exe",
            "exe": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            "cmdline": "chrome.exe",
            "cpu_percent": 3.5,
            "ram_mb": 220.75,
            "ram_percent": 1.4,
        },
    ]
    rules = [
        _rule(1, "name", "CHROME.EXE"),
        _rule(2, "executable", "C:/Program Files/Google/Chrome/Application/chrome.exe"),
        _rule(3, "name", "missing.exe"),
    ]

    result = match_and_aggregate(procs, rules, os_type="windows")

    assert result[0].running is True
    assert result[0].instance_count == 2
    assert result[0].cpu_percent == 10.0
    assert result[0].ram_mb == 401.0
    assert [p.pid for p in result[0].pids] == [1001, 1002]

    assert result[1].running is True
    assert result[1].instance_count == 2

    assert result[2].running is False
    assert result[2].instance_count == 0
    assert result[2].cpu_percent == 0.0
    assert result[2].ram_mb == 0.0


def test_linux_case_sensitive_and_exe_basename_matching() -> None:
    procs = [
        {
            "pid": 200,
            "name": "python3",
            "exe": "/usr/bin/python3",
            "cmdline": "python3 stress.py",
            "cpu_percent": 12.5,
            "ram_mb": 42.0,
            "ram_percent": 0.5,
        }
    ]
    rules = [
        _rule(1, "name", "Python3"),
        _rule(2, "executable", "python3"),
        _rule(3, "executable", "/usr/bin/python3"),
    ]

    result = match_and_aggregate(procs, rules, os_type="linux")

    assert result[0].running is False
    assert result[1].running is True
    assert result[2].running is True
