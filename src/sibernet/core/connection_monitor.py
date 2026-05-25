from __future__ import annotations

import re
import subprocess
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, List, Optional

SUSPICIOUS_PORTS: set[int] = {
    4444, 4445, 4446,   # Metasploit defaults
    1234, 5555, 6666,   # reverse shells
    6667, 6668, 6669, 6697,  # IRC / botnets
    1337, 31337,
    5900, 5901, 3389,   # VNC / RDP when external
    9001, 9030, 9050, 9051,  # Tor
    8080, 8443, 12345, 54321,
    23, 2323,           # Telnet when remote
    0,
}

HIGH_RECV_Q = 65536  # 64 KiB
FLOOD_THRESHOLD = 20

class RiskLevel:
    NORMAL = "NORMAL"
    SUSPICIOUS = "SUSPICIOUS"
    HIGH_RECV_Q = "HIGH RECV-Q"
    FLOOD_RISK = "FLOOD RISK"

@dataclass
class Connection:
    netid: str
    state: str
    recv_q: int
    send_q: int
    local_addr: str
    local_port: int
    remote_addr: str
    remote_port: int
    process: str

    risk: str = field(default=RiskLevel.NORMAL, compare=False)
    risk_reason: str = field(default="", compare=False)

    @property
    def local_endpoint(self) -> str:
        return f"{self.local_addr}:{self.local_port}"

    @property
    def remote_endpoint(self) -> str:
        if self.remote_addr in ("*", "0.0.0.0", "::"):
            return "*"
        return f"{self.remote_addr}:{self.remote_port}"

    @property
    def protocol(self) -> str:
        return self.netid.upper()

_PROC_RE = re.compile(r'users:\(\("([^"]+)"')
_V4MAPPED_RE = re.compile(r"^::ffff:(\d+\.\d+\.\d+\.\d+)$")

def _parse_endpoint(raw: str) -> tuple[str, int]:
    if raw in ("*", "0.0.0.0:*", "[::]:*", "*:*"):
        return ("*", 0)
    # [::1]:443 or [::ffff:1.2.3.4]:80
    m6 = re.match(r"^\[(.+)\]:(\d+|\*)$", raw)
    if m6:
        addr, port_s = m6.group(1), m6.group(2)
        mv = _V4MAPPED_RE.match(addr)
        if mv:
            addr = mv.group(1)
        return addr, int(port_s) if port_s != "*" else 0
    if ":" in raw:
        idx = raw.rfind(":")
        addr = raw[:idx]
        port_s = raw[idx + 1:]
        return addr, int(port_s) if port_s.isdigit() else 0
    return raw, 0

def _parse_ss_output(output: str) -> List[Connection]:
    connections: List[Connection] = []
    lines = output.strip().splitlines()
    if not lines:
        return connections

    for line in lines[1:]:
        parts = line.split()
        if len(parts) < 6:
            continue
        netid = parts[0].lower()
        state = parts[1]
        try:
            recv_q = int(parts[2])
            send_q = int(parts[3])
        except ValueError:
            continue
        local_raw = parts[4]
        remote_raw = parts[5]
        process_raw = parts[6] if len(parts) > 6 else ""

        local_addr, local_port = _parse_endpoint(local_raw)
        remote_addr, remote_port = _parse_endpoint(remote_raw)

        m_proc = _PROC_RE.search(process_raw)
        process = m_proc.group(1) if m_proc else ""

        conn = Connection(
            netid=netid,
            state=state,
            recv_q=recv_q,
            send_q=send_q,
            local_addr=local_addr,
            local_port=local_port,
            remote_addr=remote_addr,
            remote_port=remote_port,
            process=process,
        )
        connections.append(conn)
    return connections

def _assess_risk(connections: List[Connection]) -> None:
    remote_ip_count: dict[str, int] = {}
    for c in connections:
        if c.remote_addr not in ("*", "0.0.0.0", "::"):
            remote_ip_count[c.remote_addr] = remote_ip_count.get(c.remote_addr, 0) + 1

    for c in connections:
        reasons: list[str] = []

        if c.remote_port in SUSPICIOUS_PORTS and c.remote_addr not in ("*", "0.0.0.0", "::"):
            reasons.append(f"remote port {c.remote_port} is flagged")

        if c.local_port in SUSPICIOUS_PORTS and c.state == "LISTEN":
            reasons.append(f"local listener on flagged port {c.local_port}")

        if c.recv_q > HIGH_RECV_Q:
            reasons.append(f"Recv-Q={c.recv_q} exceeds threshold")
            c.risk = RiskLevel.HIGH_RECV_Q
            c.risk_reason = "; ".join(reasons)
            continue

        cnt = remote_ip_count.get(c.remote_addr, 0)
        if cnt >= FLOOD_THRESHOLD and c.remote_addr not in ("*",):
            reasons.append(f"{cnt} connections from {c.remote_addr}")
            c.risk = RiskLevel.FLOOD_RISK
            c.risk_reason = "; ".join(reasons)
            continue

        if reasons:
            c.risk = RiskLevel.SUSPICIOUS
            c.risk_reason = "; ".join(reasons)
        else:
            c.risk = RiskLevel.NORMAL
            c.risk_reason = ""

class ConnectionMonitor:

    def __init__(
        self,
        callback: Optional[Callable[[List[Connection]], None]] = None,
        interval: float = 2.0,
    ) -> None:
        self.callback = callback
        self.interval = interval
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._last_connections: List[Connection] = []

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5.0)
            self._thread = None

    @property
    def is_running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def fetch_now(self) -> List[Connection]:
        connections = self._fetch()
        self._last_connections = connections
        return connections

    @property
    def last_connections(self) -> List[Connection]:
        return list(self._last_connections)

    def _run(self) -> None:
        while not self._stop_event.is_set():
            connections = self._fetch()
            self._last_connections = connections
            if self.callback:
                try:
                    self.callback(connections)
                except Exception:
                    pass
            self._stop_event.wait(timeout=self.interval)

    @staticmethod
    def _fetch() -> List[Connection]:
        try:
            result = subprocess.run(
                ["ss", "-tunaop"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            connections = _parse_ss_output(result.stdout)
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            connections = []
        _assess_risk(connections)
        return connections

def get_routing_table() -> str:
    try:
        r = subprocess.run(
            ["ip", "route", "show"],
            capture_output=True, text=True, timeout=5,
        )
        return r.stdout.strip() or "(empty routing table)"
    except Exception as exc:
        return f"(error: {exc})"

def get_dns_config() -> str:
    parts: list[str] = []
    try:
        with open("/etc/resolv.conf") as fh:
            content = fh.read().strip()
        parts.append("=== /etc/resolv.conf ===\n" + content)
    except OSError as exc:
        parts.append(f"=== /etc/resolv.conf ===\n(error: {exc})")

    try:
        r = subprocess.run(
            ["resolvectl", "status"],
            capture_output=True, text=True, timeout=5,
        )
        if r.returncode == 0 and r.stdout.strip():
            parts.append("\n=== resolvectl status ===\n" + r.stdout.strip())
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    return "\n".join(parts) if parts else "(no DNS configuration found)"
