from __future__ import annotations

import csv
import datetime
import os
from pathlib import Path
from typing import TYPE_CHECKING, List

if TYPE_CHECKING:
    from .connection_monitor import Connection
    from .network_diagnostics import DiagnosticStep

APP_NAME = "SIBERNET"
_TIMESTAMP_FMT = "%Y-%m-%d %H:%M:%S"
_FILENAME_FMT = "%Y%m%d_%H%M%S"

def _default_dir() -> Path:
    logs_dir = Path.home() / "Documents" / "sibernet-logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    return logs_dir

def _header_lines(title: str) -> list[str]:
    now = datetime.datetime.now().strftime(_TIMESTAMP_FMT)
    return [
        "=" * 64,
        f"  {APP_NAME} — {title}",
        f"  Generated : {now}",
        f"  © 2026 SIBERIN — https://github.com/SIBERIN/SIBERNET",
        "=" * 64,
        "",
    ]

def export_connections_txt(
    connections: "List[Connection]",
    path: str | None = None,
) -> str:
    if path is None:
        ts = datetime.datetime.now().strftime(_FILENAME_FMT)
        path = str(_default_dir() / f"connections_{ts}.txt")

    lines = _header_lines("Active Connection Snapshot")
    lines.append(
        f"{'PROTO':<7} {'STATE':<12} {'LOCAL':<25} {'REMOTE':<25} {'RISK':<14} PROCESS"
    )
    lines.append("-" * 100)

    for c in connections:
        lines.append(
            f"{c.protocol:<7} {c.state:<12} {c.local_endpoint:<25} "
            f"{c.remote_endpoint:<25} {c.risk:<14} {c.process}"
        )
        if c.risk_reason:
            lines.append(f"{'':>7}   ⚠ {c.risk_reason}")

    lines.append("")
    lines.append(f"Total connections: {len(connections)}")
    suspicious = sum(1 for c in connections if c.risk != "NORMAL")
    if suspicious:
        lines.append(f"Suspicious / flagged: {suspicious}")

    text = "\n".join(lines) + "\n"
    Path(path).write_text(text, encoding="utf-8")
    return path

def export_connections_csv(
    connections: "List[Connection]",
    path: str | None = None,
) -> str:
    if path is None:
        ts = datetime.datetime.now().strftime(_FILENAME_FMT)
        path = str(_default_dir() / f"connections_{ts}.csv")

    fieldnames = [
        "timestamp", "protocol", "state",
        "local_addr", "local_port", "remote_addr", "remote_port",
        "recv_q", "send_q", "process", "risk", "risk_reason",
    ]
    now = datetime.datetime.now().strftime(_TIMESTAMP_FMT)

    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for c in connections:
            writer.writerow({
                "timestamp": now,
                "protocol": c.protocol,
                "state": c.state,
                "local_addr": c.local_addr,
                "local_port": c.local_port,
                "remote_addr": c.remote_addr,
                "remote_port": c.remote_port,
                "recv_q": c.recv_q,
                "send_q": c.send_q,
                "process": c.process,
                "risk": c.risk,
                "risk_reason": c.risk_reason,
            })
    return path

def export_routing_txt(routing_text: str, path: str | None = None) -> str:
    if path is None:
        ts = datetime.datetime.now().strftime(_FILENAME_FMT)
        path = str(_default_dir() / f"routing_{ts}.txt")

    lines = _header_lines("Routing Table")
    lines.append(routing_text)
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path

def export_dns_txt(dns_text: str, path: str | None = None) -> str:
    if path is None:
        ts = datetime.datetime.now().strftime(_FILENAME_FMT)
        path = str(_default_dir() / f"dns_{ts}.txt")

    lines = _header_lines("DNS Configuration")
    lines.append(dns_text)
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path

def export_diagnostics_txt(
    steps: "List[DiagnosticStep]",
    path: str | None = None,
) -> str:
    if path is None:
        ts = datetime.datetime.now().strftime(_FILENAME_FMT)
        path = str(_default_dir() / f"diagnostics_{ts}.txt")

    lines = _header_lines("Network Diagnostics Report")

    for step in steps:
        status = step.status.value.upper() if hasattr(step.status, "value") else str(step.status)
        lines.append(f"[{status}] {step.name}")
        if step.description:
            lines.append(f"  {step.description}")
        if step.details:
            lines.append(f"  Details : {step.details}")
        if getattr(step, "troubleshooting_tip", "") and status == "FAILED":
            lines.append(f"  Tip     : {step.troubleshooting_tip}")
        if getattr(step, "duration_ms", 0):
            lines.append(f"  Time    : {step.duration_ms} ms")
        lines.append("")

    from ..core import network_diagnostics as _nd
    passed = sum(1 for s in steps if s.status == _nd.DiagnosticStatus.PASSED)
    failed = sum(1 for s in steps if s.status == _nd.DiagnosticStatus.FAILED)
    warn = sum(1 for s in steps if s.status == _nd.DiagnosticStatus.WARNING)
    lines += [
        "─" * 40,
        f"Passed: {passed}  Failed: {failed}  Warnings: {warn}",
    ]

    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path

def export_diagnostics_csv(
    steps: "List[DiagnosticStep]",
    path: str | None = None,
) -> str:
    if path is None:
        ts = datetime.datetime.now().strftime(_FILENAME_FMT)
        path = str(_default_dir() / f"diagnostics_{ts}.csv")

    now = datetime.datetime.now().strftime(_TIMESTAMP_FMT)
    fieldnames = ["timestamp", "name", "status", "description",
                  "details", "troubleshooting_tip", "duration_ms"]

    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for step in steps:
            writer.writerow({
                "timestamp": now,
                "name": step.name,
                "status": step.status.value if hasattr(step.status, "value") else step.status,
                "description": step.description,
                "details": getattr(step, "details", ""),
                "troubleshooting_tip": getattr(step, "troubleshooting_tip", ""),
                "duration_ms": getattr(step, "duration_ms", 0),
            })
    return path
