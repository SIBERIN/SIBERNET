
from __future__ import annotations

import re
import socket
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk

from .translation import _

# Shared helpers

def _run_cmd(args: list[str], timeout: int = 30) -> str:
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return (r.stdout + r.stderr).strip()
    except FileNotFoundError:
        return f"(command not found: {args[0]})"
    except subprocess.TimeoutExpired:
        return "(command timed out)"
    except Exception as exc:
        return f"(error: {exc})"

# Generic tool card — title + input form + output TextView

class _ToolCard(Gtk.Box):

    def __init__(
        self,
        icon: str,
        title: str,
        button_label: str,
        *,
        input_placeholder: str = "",
        extra_inputs: list[tuple[str, str]] | None = None,
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add_css_class("card")
        self.set_margin_start(4)
        self.set_margin_end(4)
        self.set_margin_top(4)
        self.set_margin_bottom(4)
        self._running = False
        self._proc: Optional[subprocess.Popen] = None

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        hdr.set_margin_start(14)
        hdr.set_margin_end(14)
        hdr.set_margin_top(12)
        hdr.set_margin_bottom(6)

        ic = Gtk.Image.new_from_icon_name(icon)
        ic.set_pixel_size(22)
        ic.add_css_class("accent")
        hdr.append(ic)

        lbl = Gtk.Label()
        lbl.set_markup(f"<b>{title}</b>")
        lbl.set_halign(Gtk.Align.START)
        lbl.set_hexpand(True)
        hdr.append(lbl)

        self.append(hdr)
        self.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        form = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        form.set_margin_start(10)
        form.set_margin_end(10)
        form.set_margin_top(8)
        form.set_margin_bottom(6)

        self.main_entry = Gtk.Entry()
        self.main_entry.set_placeholder_text(input_placeholder)
        self.main_entry.set_hexpand(True)
        self.main_entry.connect("activate", self._on_run)
        form.append(self.main_entry)

        # Extra (secondary) inputs
        self._extra_entries: dict[str, Gtk.Entry] = {}
        if extra_inputs:
            for (key, placeholder) in extra_inputs:
                e = Gtk.Entry()
                e.set_placeholder_text(placeholder)
                e.set_width_chars(max(6, len(placeholder)))
                e.connect("activate", self._on_run)
                form.append(e)
                self._extra_entries[key] = e

        self._run_btn = Gtk.Button(label=button_label)
        self._run_btn.add_css_class("suggested-action")
        self._run_btn.connect("clicked", self._on_run)
        form.append(self._run_btn)

        self._stop_btn = Gtk.Button(label=_("Stop"))
        self._stop_btn.add_css_class("destructive-action")
        self._stop_btn.connect("clicked", self._on_stop)
        self._stop_btn.set_visible(False)
        form.append(self._stop_btn)

        self._spinner = Gtk.Spinner()
        self._spinner.set_size_request(20, 20)
        self._spinner.set_visible(False)
        form.append(self._spinner)

        clr_btn = Gtk.Button()
        clr_btn.set_icon_name("edit-clear-symbolic")
        clr_btn.add_css_class("flat")
        clr_btn.set_tooltip_text(_("Clear output"))
        clr_btn.connect("clicked", lambda _: self._set_output(""))
        form.append(clr_btn)

        self.append(form)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_min_content_height(130)
        scrolled.set_vexpand(True)
        scrolled.set_margin_start(10)
        scrolled.set_margin_end(10)
        scrolled.set_margin_bottom(10)

        self._buf = Gtk.TextBuffer()
        self._tv = Gtk.TextView(buffer=self._buf)
        self._tv.set_editable(False)
        self._tv.set_cursor_visible(False)
        self._tv.set_monospace(True)
        self._tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        scrolled.set_child(self._tv)
        self.append(scrolled)

    # Public / override points

    def _on_run(self, *_) -> None:
        raise NotImplementedError

    def _on_stop(self, *_) -> None:
        if self._proc:
            try:
                self._proc.terminate()
            except Exception:
                pass

    def _set_output(self, text: str) -> None:
        self._buf.set_text(text)

    def _append_output(self, text: str) -> None:
        end = self._buf.get_end_iter()
        self._buf.insert(end, text)
        # Auto-scroll
        adj = self._tv.get_parent().get_vadjustment() if self._tv.get_parent() else None
        if adj:
            adj.set_value(adj.get_upper())

    def _set_running(self, running: bool) -> None:
        self._running = running
        self._run_btn.set_sensitive(not running)
        self._stop_btn.set_visible(running)
        self._spinner.set_visible(running)
        if running:
            self._spinner.start()
        else:
            self._spinner.stop()

    def _run_in_thread(self, fn: Callable) -> None:
        self._set_running(True)
        threading.Thread(target=fn, daemon=True).start()

    def _done(self) -> None:
        GLib.idle_add(self._set_running, False)

    def _gui_append(self, text: str) -> None:
        GLib.idle_add(self._append_output, text)

    def _stream_proc(self, args: list[str], timeout: int = 60) -> bool:
        try:
            proc = subprocess.Popen(
                args,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                text=True,
                bufsize=1,
            )
            self._proc = proc
            for line in proc.stdout:
                if not self._running:
                    proc.terminate()
                    break
                self._gui_append(line)
            proc.stdout.close()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
            return proc.returncode == 0
        except FileNotFoundError:
            self._gui_append(f"(command not found: {args[0]})\n")
            return False
        except Exception as exc:
            self._gui_append(f"(error: {exc})\n")
            return False

# Ping Tool

class _PingCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "go-next-symbolic", _("Ping"),
            _("Ping"),
            input_placeholder="hostname or IP (e.g. 8.8.8.8)",
            extra_inputs=[("count", "count (0=∞)")]
        )

    def _on_run(self, *_) -> None:
        host = self.main_entry.get_text().strip()
        if not host:
            self._set_output(_("Enter a hostname or IP address."))
            return
        count_str = self._extra_entries["count"].get_text().strip()
        try:
            count = int(count_str)
        except ValueError:
            count = 10

        self._set_output(f"$ ping {'(continuous)' if count == 0 else f'-c {count}'} {host}\n")
        self._run_in_thread(lambda: self._worker(host, count))

    def _worker(self, host: str, count: int) -> None:
        args = ["ping"]
        if count > 0:
            args += ["-c", str(count)]
        args.append(host)
        try:
            self._proc = subprocess.Popen(
                args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1
            )
            for line in self._proc.stdout:
                self._gui_append(line)
            self._proc.wait()
        except FileNotFoundError:
            self._gui_append("(ping not found)\n")
        except Exception as exc:
            self._gui_append(f"(error: {exc})\n")
        finally:
            self._proc = None
            self._done()

# Traceroute

class _TracerouteCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "go-next-symbolic", _("Traceroute"),
            _("Trace"),
            input_placeholder="hostname or IP"
        )

    def _on_run(self, *_) -> None:
        host = self.main_entry.get_text().strip()
        if not host:
            self._set_output(_("Enter a hostname or IP address."))
            return
        self._set_output(f"$ traceroute {host}\n")
        self._run_in_thread(lambda: self._worker(host))

    def _worker(self, host: str) -> None:
        # Try traceroute, fall back to tracepath
        for cmd in (["traceroute", "-n", host], ["tracepath", "-n", host]):
            try:
                self._proc = subprocess.Popen(
                    cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, bufsize=1
                )
                for line in self._proc.stdout:
                    self._gui_append(line)
                self._proc.wait()
                self._proc = None
                self._done()
                return
            except FileNotFoundError:
                continue
        self._gui_append("(traceroute / tracepath not found. Install: sudo apt install traceroute)\n")
        self._done()

# Port Scanner (custom range)

class _PortScanCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "security-medium-symbolic", _("Port Scanner"),
            _("Scan"),
            input_placeholder="IP address (e.g. 192.168.1.1)",
            extra_inputs=[("ports", "port range (e.g. 1-1024)")]
        )

    def _on_run(self, *_) -> None:
        host = self.main_entry.get_text().strip()
        port_range = self._extra_entries["ports"].get_text().strip() or "1-1024"
        if not host:
            self._set_output(_("Enter an IP address."))
            return
        self._set_output(f"Scanning {host}  ports {port_range} …\n\n")
        self._run_in_thread(lambda: self._worker(host, port_range))

    def _worker(self, host: str, port_range: str) -> None:
        # Parse range
        try:
            if "-" in port_range:
                lo, hi = [int(x) for x in port_range.split("-", 1)]
            else:
                lo = hi = int(port_range)
        except ValueError:
            GLib.idle_add(self._set_output, "Invalid port range.\n")
            self._done()
            return

        open_ports: list[int] = []
        total = hi - lo + 1
        for i, port in enumerate(range(lo, hi + 1)):
            if not self._running:
                break
            try:
                with socket.create_connection((host, port), timeout=0.4):
                    open_ports.append(port)
                    self._gui_append(f"  OPEN   {port}\n")
            except (OSError, socket.timeout):
                pass
            if (i + 1) % 100 == 0:
                pct = int((i + 1) / total * 100)
                self._gui_append(f"  … {pct}% ({i+1}/{total})\n")

        self._gui_append(f"\nDone. {len(open_ports)} open port(s) found.\n")
        self._done()

# DNS Lookup

class _DNSLookupCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "edit-find-symbolic", _("DNS Lookup"),
            _("Lookup"),
            input_placeholder="domain or IP (e.g. example.com)",
            extra_inputs=[("type", "record type (A/AAAA/MX/NS/TXT)")]
        )

    def _on_run(self, *_) -> None:
        host = self.main_entry.get_text().strip()
        rtype = self._extra_entries["type"].get_text().strip().upper() or "A"
        if not host:
            self._set_output(_("Enter a domain name or IP address."))
            return
        self._set_output(f"$ dig +short {host} {rtype}\n")
        self._run_in_thread(lambda: self._worker(host, rtype))

    def _worker(self, host: str, rtype: str) -> None:
        import shutil
        if shutil.which("dig"):
            self._stream_proc(["dig", host, rtype], timeout=10)
        elif shutil.which("host"):
            self._stream_proc(["host", "-t", rtype, host], timeout=10)
        elif shutil.which("nslookup"):
            self._stream_proc(["nslookup", "-type=" + rtype, host], timeout=10)
        else:
            try:
                addrs = socket.getaddrinfo(host, None)
                ips = {r[4][0] for r in addrs}
                self._gui_append("\n".join(sorted(ips)) + "\n")
            except Exception as exc:
                self._gui_append(f"(error: {exc})\n")
        self._done()

# Whois Lookup

class _WhoisCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "help-about-symbolic", _("Whois"),
            _("Lookup"),
            input_placeholder="domain or IP (e.g. google.com / 8.8.8.8)"
        )

    def _on_run(self, *_) -> None:
        target = self.main_entry.get_text().strip()
        if not target:
            self._set_output(_("Enter a domain or IP address."))
            return
        self._set_output(f"$ whois {target}\n")
        self._run_in_thread(lambda: self._worker(target))

    def _worker(self, target: str) -> None:
        self._stream_proc(["whois", target], timeout=15)
        self._done()

# IP Geolocation

class _GeoIPCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "find-location-symbolic", _("IP Geolocation"),
            _("Lookup"),
            input_placeholder="IP address (leave blank for your own IP)"
        )

    def _on_run(self, *_) -> None:
        ip = self.main_entry.get_text().strip()
        target = ip if ip else ""
        self._set_output(f"Looking up geolocation for: {target or '(my IP)'} …\n")
        self._run_in_thread(lambda: self._worker(target))

    def _worker(self, ip: str) -> None:
        try:
            import requests
            url = f"http://ip-api.com/json/{ip}?fields=status,message,country,regionName,city,zip,lat,lon,isp,org,as,query"
            r = requests.get(url, timeout=8)
            d = r.json()
            if d.get("status") == "success":
                lines = [
                    f"  IP        : {d.get('query','')}",
                    f"  Country   : {d.get('country','')}",
                    f"  Region    : {d.get('regionName','')}",
                    f"  City      : {d.get('city','')}",
                    f"  ZIP       : {d.get('zip','')}",
                    f"  Lat/Lon   : {d.get('lat','')}, {d.get('lon','')}",
                    f"  ISP       : {d.get('isp','')}",
                    f"  Org       : {d.get('org','')}",
                    f"  AS        : {d.get('as','')}",
                ]
                self._gui_append("\n".join(lines) + "\n")
            else:
                self._gui_append(f"Error: {d.get('message','unknown')}\n")
        except Exception as exc:
            self._gui_append(f"(error: {exc})\n")
        self._done()

# ARP Table

class _ARPCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "network-workgroup-symbolic", _("ARP Table"),
            _("Refresh"),
            input_placeholder="(interface, optional — leave blank for all)"
        )

    def _on_run(self, *_) -> None:
        iface = self.main_entry.get_text().strip()
        self._set_output("Loading ARP/neighbour table …\n")
        self._run_in_thread(lambda: self._worker(iface))

    def _worker(self, iface: str) -> None:
        args = ["ip", "neigh", "show"]
        if iface:
            args += ["dev", iface]
        result = _run_cmd(args)
        if not result:
            result = "(empty ARP table)"
        out = f"{'IP ADDRESS':<22} {'MAC ADDRESS':<20} {'IFACE':<12} STATE\n"
        out += "─" * 70 + "\n"
        for line in result.splitlines():
            parts = line.split()
            if len(parts) >= 5:
                ip_addr = parts[0]
                mac = next((p for p in parts if ":" in p and len(p) == 17), "")
                iface_name = parts[2] if len(parts) > 2 else ""
                state = parts[-1]
                out += f"{ip_addr:<22} {mac:<20} {iface_name:<12} {state}\n"
            else:
                out += line + "\n"
        GLib.idle_add(self._set_output, out)
        self._done()

# Bandwidth Monitor

class _BandwidthCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "system-run-symbolic", _("Bandwidth Monitor"),
            _("Start"),
            input_placeholder="interface (e.g. eth0, wlan0 — blank=auto-detect)"
        )
        self._prev: dict[str, tuple[int, int]] = {}

    def _on_run(self, *_) -> None:
        iface = self.main_entry.get_text().strip()
        self._set_output(f"Monitoring bandwidth — interval 1 s …\n\n")
        self._prev = {}
        self._run_in_thread(lambda: self._worker(iface))

    def _on_stop(self, *_) -> None:
        self._running = False

    def _worker(self, iface: str) -> None:
        def read_stats() -> dict[str, tuple[int, int]]:
            stats: dict[str, tuple[int, int]] = {}
            try:
                with open("/proc/net/dev") as fh:
                    for line in fh:
                        line = line.strip()
                        if ":" not in line:
                            continue
                        name, data = line.split(":", 1)
                        name = name.strip()
                        if iface and name != iface:
                            continue
                        cols = data.split()
                        rx_bytes = int(cols[0])
                        tx_bytes = int(cols[8])
                        stats[name] = (rx_bytes, tx_bytes)
            except Exception:
                pass
            return stats

        prev = read_stats()
        time.sleep(1)

        while self._running:
            curr = read_stats()
            ts = time.strftime("%H:%M:%S")
            lines = [f"[{ts}]\n"]
            for name, (rx, tx) in sorted(curr.items()):
                if name == "lo":
                    continue
                prx, ptx = prev.get(name, (rx, tx))
                drx = max(0, rx - prx) / 1024  # KB/s
                dtx = max(0, tx - ptx) / 1024
                lines.append(f"  {name:<12}  ↓ {drx:8.1f} KB/s   ↑ {dtx:8.1f} KB/s\n")
            self._gui_append("".join(lines) + "\n")
            prev = curr
            time.sleep(1)

        self._done()

# Network Interfaces

class _InterfacesCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "emblem-system-symbolic", _("Network Interfaces"),
            _("Show"),
            input_placeholder="(leave blank for all interfaces)"
        )

    def _on_run(self, *_) -> None:
        iface = self.main_entry.get_text().strip()
        self._set_output("Loading interface info …\n")
        self._run_in_thread(lambda: self._worker(iface))

    def _worker(self, iface: str) -> None:
        args = ["ip", "addr", "show"]
        if iface:
            args.append(iface)
        addr_info = _run_cmd(args)
        link_info = _run_cmd(["ip", "link", "show"] + ([iface] if iface else []))
        out = "=== ip addr show ===\n" + addr_info
        out += "\n\n=== ip link show ===\n" + link_info
        GLib.idle_add(self._set_output, out)
        self._done()

# WOL Sender

class _WOLCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "system-shutdown-symbolic", _("Wake on LAN"),
            _("Send Magic Packet"),
            input_placeholder="MAC address (e.g. AA:BB:CC:DD:EE:FF)",
            extra_inputs=[("broadcast", "broadcast IP (default: 255.255.255.255)")]
        )

    def _on_run(self, *_) -> None:
        mac = self.main_entry.get_text().strip()
        broadcast = self._extra_entries["broadcast"].get_text().strip() or "255.255.255.255"
        if not mac:
            self._set_output(_("Enter a MAC address."))
            return
        self._set_output(f"Sending WOL magic packet to {mac} via {broadcast} …\n")
        self._run_in_thread(lambda: self._worker(mac, broadcast))

    def _worker(self, mac: str, broadcast: str) -> None:
        try:
            from ..core.wol import WakeOnLan
            if not WakeOnLan.validate_mac(mac):
                self._gui_append(f"Invalid MAC address: {mac}\nExpected format: AA:BB:CC:DD:EE:FF\n")
            elif WakeOnLan.send_magic_packet(mac, broadcast):
                self._gui_append(f"✓ Magic packet sent to {mac} via {broadcast}\n")
            else:
                self._gui_append(f"✗ Failed to send magic packet — check MAC address and network.\n")
        except Exception as exc:
            self._gui_append(f"Error: {exc}\n")
        self._done()

# HTTP Header Inspector

class _HTTPHeaderCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "zoom-in-symbolic", _("HTTP Header Inspector"),
            _("Fetch"),
            input_placeholder="URL (e.g. https://example.com)"
        )

    def _on_run(self, *_) -> None:
        url = self.main_entry.get_text().strip()
        if not url:
            self._set_output(_("Enter a URL."))
            return
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        self._set_output(f"$ curl -I {url}\n\n")
        self._run_in_thread(lambda: self._worker(url))

    def _worker(self, url: str) -> None:
        import shutil
        if shutil.which("curl"):
            self._stream_proc(
                ["curl", "-I", "-L", "--max-time", "10", "--user-agent", "SIBERNET/1.0", url],
                timeout=15,
            )
        else:
            try:
                import urllib.request
                req = urllib.request.Request(url, method="HEAD")
                with urllib.request.urlopen(req, timeout=10) as resp:
                    self._gui_append(
                        f"HTTP/{resp.version//10}.{resp.version%10} {resp.status} {resp.reason}\n"
                    )
                    for k, v in resp.headers.items():
                        self._gui_append(f"{k}: {v}\n")
            except Exception as exc:
                self._gui_append(f"(error: {exc})\n")
        self._done()

# SSL Certificate Inspector

class _SSLCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "security-high-symbolic", _("SSL Certificate"),
            _("Inspect"),
            input_placeholder="hostname (e.g. github.com)",
            extra_inputs=[("port", "port")]
        )
    def _on_run(self, *_) -> None:
        host = self.main_entry.get_text().strip()
        port_str = self._extra_entries["port"].get_text().strip() or "443"
        if not host:
            self._set_output(_("Enter a hostname."))
            return
        try:
            port = int(port_str)
        except ValueError:
            port = 443
        self._set_output(f"Inspecting TLS certificate for {host}:{port} …\n\n")
        self._run_in_thread(lambda: self._worker(host, port))

    def _worker(self, host: str, port: int) -> None:
        import shutil, ssl
        if shutil.which("openssl"):
            self._stream_proc(
                ["openssl", "s_client", "-connect", f"{host}:{port}", "-showcerts", "-servername", host],
                timeout=10,
            )
        else:
            try:
                ctx = ssl.create_default_context()
                with ctx.wrap_socket(
                    socket.create_connection((host, port), timeout=8), server_hostname=host
                ) as ssock:
                    cert = ssock.getpeercert()
                    self._gui_append(
                        f"  Subject     : {dict(x[0] for x in cert.get('subject', []))}\n"
                        f"  Issuer      : {dict(x[0] for x in cert.get('issuer', []))}\n"
                        f"  Not Before  : {cert.get('notBefore','')}\n"
                        f"  Not After   : {cert.get('notAfter','')}\n"
                        f"  Protocol    : {ssock.version()}\n"
                        f"  Cipher      : {ssock.cipher()}\n"
                    )
            except Exception as exc:
                self._gui_append(f"(error: {exc})\n")
        self._done()

# Network Calculator

class _NetCalcCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "document-properties-symbolic", _("Network Calculator"),
            _("Calculate"),
            input_placeholder="CIDR (e.g. 192.168.1.0/24 or 10.0.0.5/22)"
        )

    def _on_run(self, *_) -> None:
        cidr = self.main_entry.get_text().strip()
        if not cidr:
            self._set_output(_("Enter a CIDR notation."))
            return
        self._run_in_thread(lambda: self._worker(cidr))

    def _worker(self, cidr: str) -> None:
        import ipaddress
        try:
            net = ipaddress.ip_interface(cidr)
            n = net.network
            out = (
                f"  Input          : {cidr}\n"
                f"  IP Address     : {net.ip}\n"
                f"  Network        : {n.network_address}\n"
                f"  Broadcast      : {n.broadcast_address}\n"
                f"  Netmask        : {n.netmask}\n"
                f"  Prefix Length  : /{n.prefixlen}\n"
                f"  Host Min       : {n.network_address + 1}\n"
                f"  Host Max       : {n.broadcast_address - 1}\n"
                f"  Total Hosts    : {n.num_addresses}\n"
                f"  Usable Hosts   : {max(0, n.num_addresses - 2)}\n"
                f"  IP Version     : IPv{n.version}\n"
                f"  Is Private     : {net.ip.is_private}\n"
                f"  Is Global      : {net.ip.is_global}\n"
            )
        except ValueError as exc:
            out = f"Invalid CIDR: {exc}\n"
        GLib.idle_add(self._set_output, out)
        self._done()

# MTR — My Traceroute (ping + traceroute combined)

class _MTRCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "network-wired-symbolic", _("MTR / My Traceroute"),
            _("Run"),
            input_placeholder="hostname or IP",
            extra_inputs=[("count", "cycles (default 10)")]
        )

    def _on_run(self, *_) -> None:
        host = self.main_entry.get_text().strip()
        if not host:
            self._set_output(_("Enter a hostname or IP address."))
            return
        count_str = self._extra_entries["count"].get_text().strip()
        try:
            count = max(1, int(count_str))
        except ValueError:
            count = 10
        self._set_output(f"$ mtr --report -c {count} {host}\n")
        self._run_in_thread(lambda: self._worker(host, count))

    def _worker(self, host: str, count: int) -> None:
        import shutil
        if shutil.which("mtr"):
            self._stream_proc(
                ["mtr", "--report", "--report-wide", "-c", str(count), host], timeout=60
            )
        elif shutil.which("traceroute"):
            self._gui_append("mtr not found — falling back to traceroute\n")
            self._stream_proc(["traceroute", "-n", host], timeout=30)
        else:
            self._stream_proc(["tracepath", host], timeout=30)
        self._done()

# Nmap — Quick network/port scan

class _NmapCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "security-high-symbolic", _("Nmap Scanner"),
            _("Scan"),
            input_placeholder="IP / range (e.g. 192.168.1.0/24)",
            extra_inputs=[("flags", "flags (e.g. -sV -O)")]
        )

    def _on_run(self, *_) -> None:
        target = self.main_entry.get_text().strip()
        if not target:
            self._set_output(_("Enter a host, IP, or CIDR range."))
            return
        flags_str = self._extra_entries["flags"].get_text().strip()
        flags = flags_str.split() if flags_str else ["-sn"]
        self._set_output(f"$ nmap {' '.join(flags)} {target}\n")
        self._run_in_thread(lambda: self._worker(target, flags))

    def _worker(self, target: str, flags: list[str]) -> None:
        self._stream_proc(["nmap"] + flags + [target], timeout=120)
        self._done()

# IP Route Lookup — routing decision for a specific destination

class _IPRouteCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "emblem-system-symbolic", _("IP Route Lookup"),
            _("Lookup"),
            input_placeholder="destination IP (e.g. 8.8.8.8)",
        )

    def _on_run(self, *_) -> None:
        dest = self.main_entry.get_text().strip()
        if not dest:
            self._set_output(_("Enter a destination IP address."))
            return
        self._set_output(f"$ ip route get {dest}\n")
        self._run_in_thread(lambda: self._worker(dest))

    def _worker(self, dest: str) -> None:
        self._stream_proc(["ip", "route", "get", dest], timeout=10)
        self._gui_append("\n--- Routing Table ---\n")
        self._stream_proc(["ip", "route", "show"], timeout=10)
        self._done()

# mDNS Browser — Avahi/Zeroconf service discovery

class _mDNSCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "network-wireless-symbolic", _("mDNS / Avahi Browser"),
            _("Browse"),
            input_placeholder="service type (blank = all, e.g. _http._tcp)",
        )

    def _on_run(self, *_) -> None:
        svc = self.main_entry.get_text().strip()
        if svc:
            args = ["avahi-browse", svc, "-r", "-t"]
            self._set_output(f"$ avahi-browse {svc} -r -t\n")
        else:
            args = ["avahi-browse", "-a", "-r", "-t"]
            self._set_output("$ avahi-browse -a -r -t\n")
        self._run_in_thread(lambda: self._worker(args))

    def _worker(self, args: list[str]) -> None:
        self._stream_proc(args, timeout=15)
        self._done()

# Socket Statistics — ss -s summary

class _SocketStatsCard(_ToolCard):
    def __init__(self) -> None:
        super().__init__(
            "system-run-symbolic", _("Socket Statistics"),
            _("Refresh"),
            input_placeholder="optional filter (e.g. sport :80)",
        )

    def _on_run(self, *_) -> None:
        filt = self.main_entry.get_text().strip()
        self._set_output("$ ss -s  (summary)\n")
        self._run_in_thread(lambda: self._worker(filt))

    def _worker(self, filt: str) -> None:
        self._stream_proc(["ss", "-s"], timeout=10)
        self._gui_append("\n--- TCP connections ---\n")
        self._stream_proc(["ss", "-tnp"] + (filt.split() if filt else []), timeout=10)
        self._gui_append("\n--- UDP sockets ---\n")
        self._stream_proc(["ss", "-unp"], timeout=10)
        self._done()

# Speed Test — internet bandwidth via curl

class _SpeedTestCard(_ToolCard):
    _CLOUDFLARE_URL = "https://speed.cloudflare.com/__down?bytes=50000000"

    def __init__(self) -> None:
        super().__init__(
            "media-seek-forward-symbolic", _("Speed Test"),
            _("Test"),
            input_placeholder="fallback URL (blank = auto)",
        )

    def _on_run(self, *_) -> None:
        url = self.main_entry.get_text().strip()
        self._set_output("")
        self._run_in_thread(lambda: self._worker(url))

    def _cloudflare_test(self, url: str) -> None:
        import urllib.request
        import time as _time
        test_url = url or self._CLOUDFLARE_URL
        self._gui_append(f"Fallback test: {test_url}\n")
        try:
            start = _time.monotonic()
            received = 0
            last_tick = start
            with urllib.request.urlopen(test_url, timeout=35) as resp:
                while self._running:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    received += len(chunk)
                    now = _time.monotonic()
                    if now - last_tick >= 1.0:
                        speed = received * 8 / ((now - start) * 1_000_000)
                        self._gui_append(
                            f"  {received / 1_000_000:.1f} MB  —  {speed:.2f} Mbps\n"
                        )
                        last_tick = now
            elapsed = _time.monotonic() - start
            if received and elapsed:
                final = received * 8 / (elapsed * 1_000_000)
                self._gui_append(
                    f"\nDownload : {final:.2f} Mbps"
                    f"  ({received / 1_000_000:.1f} MB in {elapsed:.1f}s)\n"
                )
        except Exception as exc:
            self._gui_append(f"Error: {exc}\n")

    def _worker(self, url: str) -> None:
        import shutil
        # 'speedtest' and 'speedtest-cli' are the same Python package on most
        # Debian/Ubuntu systems — try both names, use whichever is found first.
        cmd = shutil.which("speedtest-cli") or shutil.which("speedtest")
        if cmd:
            self._gui_append(f"$ {cmd.rsplit('/', 1)[-1]}\n")
            self._stream_proc([cmd, "--no-pre-allocate"], timeout=90)
        else:
            self._gui_append(
                "speedtest-cli not found.\n"
                "Install: sudo apt install speedtest-cli\n\n"
            )
            self._cloudflare_test(url)
        self._done()

# Sidebar metadata — display name + icon per tool class

_TOOL_INFO: dict[type, tuple[str, str]] = {
    _PingCard:         ("Ping",               "go-next-symbolic"),
    _MTRCard:          ("MTR Traceroute",      "network-wired-symbolic"),
    _TracerouteCard:   ("Traceroute",          "go-next-symbolic"),
    _SpeedTestCard:    ("Speed Test",          "media-seek-forward-symbolic"),
    _PortScanCard:     ("Port Scanner",        "security-medium-symbolic"),
    _NmapCard:         ("Nmap Scanner",        "security-high-symbolic"),
    _ARPCard:          ("ARP Table",           "network-wired-symbolic"),
    _mDNSCard:         ("mDNS Browser",        "network-wireless-symbolic"),
    _DNSLookupCard:    ("DNS Lookup",          "edit-find-symbolic"),
    _WhoisCard:        ("Whois Lookup",        "help-about-symbolic"),
    _GeoIPCard:        ("IP Geolocation",      "find-location-symbolic"),
    _HTTPHeaderCard:   ("HTTP Headers",        "zoom-in-symbolic"),
    _SSLCard:          ("SSL Certificate",     "channel-secure-symbolic"),
    _IPRouteCard:      ("IP Route Lookup",     "emblem-system-symbolic"),
    _BandwidthCard:    ("Bandwidth Monitor",   "system-run-symbolic"),
    _SocketStatsCard:  ("Socket Statistics",   "system-run-symbolic"),
    _InterfacesCard:   ("Network Interfaces",  "network-wired-symbolic"),
    _WOLCard:          ("Wake-on-LAN",         "system-shutdown-symbolic"),
    _NetCalcCard:      ("IP/CIDR Calculator",  "document-properties-symbolic"),
}

_SIDEBAR_CATEGORIES: list[tuple[str, str, list[type]]] = [
    ("Connectivity",  "network-wired-symbolic",
     [_PingCard, _MTRCard, _TracerouteCard, _SpeedTestCard]),
    ("Discovery",     "system-search-symbolic",
     [_PortScanCard, _NmapCard, _ARPCard, _mDNSCard]),
    ("DNS & Web",     "network-server-symbolic",
     [_DNSLookupCard, _WhoisCard, _GeoIPCard, _HTTPHeaderCard, _SSLCard]),
    ("Routing",       "emblem-system-symbolic",
     [_IPRouteCard]),
    ("Interfaces",    "computer-symbolic",
     [_BandwidthCard, _SocketStatsCard, _InterfacesCard, _WOLCard]),
    ("Calculator",    "document-properties-symbolic",
     [_NetCalcCard]),
]

# Top-level Tools Tab  — modern sidebar split-view

class ToolsTab(Gtk.Box):

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        # Instantiate all tool cards up-front (one instance per class)
        self._cards: dict[type, _ToolCard] = {}
        for _cat_name, _cat_icon, tools in _SIDEBAR_CATEGORIES:
            for cls in tools:
                if cls not in self._cards:
                    self._cards[cls] = cls()

        # State
        self._row_to_class: dict[Gtk.ListBoxRow, type] = {}
        self._class_to_page: dict[type, str] = {}
        self._cat_header_rows: dict[str, Gtk.ListBoxRow] = {}
        self._cat_tool_classes: dict[str, list[type]] = {}
        self._search_query = ""
        self._listbox: Optional[Gtk.ListBox] = None
        self._stack: Optional[Gtk.Stack] = None

        banner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        banner.set_margin_start(16)
        banner.set_margin_end(16)
        banner.set_margin_top(10)
        banner.set_margin_bottom(8)

        bic = Gtk.Image.new_from_icon_name("system-run-symbolic")
        bic.set_pixel_size(20)
        bic.add_css_class("accent")
        banner.append(bic)

        blbl = Gtk.Label()
        blbl.set_markup(
            f"<b>{_('Network Tools')}</b>  "
            f"<span size='small' alpha='60%'>— {len(self._cards)} utilities</span>"
        )
        banner.append(blbl)
        self.append(banner)
        self.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        paned.set_vexpand(True)
        paned.set_position(220)
        paned.set_shrink_start_child(False)
        paned.set_resize_start_child(False)
        paned.set_start_child(self._build_sidebar())
        paned.set_end_child(self._build_right_panel())
        self.append(paned)

        # Default: select the first tool
        self._select_first_tool()

    # Sidebar

    def _build_sidebar(self) -> Gtk.Widget:
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        # Search bar
        search = Gtk.SearchEntry()
        search.set_placeholder_text(_("Search tools…"))
        search.set_margin_start(8)
        search.set_margin_end(8)
        search.set_margin_top(8)
        search.set_margin_bottom(6)
        search.connect("search-changed", self._on_search_changed)
        sidebar.append(search)
        sidebar.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        # Scrollable list
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)

        lb = Gtk.ListBox()
        lb.set_selection_mode(Gtk.SelectionMode.SINGLE)
        lb.add_css_class("navigation-sidebar")
        lb.connect("row-selected", self._on_row_selected)
        lb.set_filter_func(self._filter_row)
        self._listbox = lb

        for cat_name, cat_icon, tools in _SIDEBAR_CATEGORIES:
            self._cat_tool_classes[cat_name] = list(tools)

            # ── Category header (non-selectable) ──
            hdr = Gtk.ListBoxRow()
            hdr.set_selectable(False)
            hdr.set_activatable(False)
            hdr_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            hdr_box.set_margin_start(12)
            hdr_box.set_margin_top(10)
            hdr_box.set_margin_bottom(3)
            hdr_ic = Gtk.Image.new_from_icon_name(cat_icon)
            hdr_ic.set_pixel_size(12)
            hdr_ic.add_css_class("dim-label")
            hdr_box.append(hdr_ic)
            hdr_lbl = Gtk.Label(label=cat_name.upper())
            hdr_lbl.add_css_class("caption")
            hdr_lbl.add_css_class("dim-label")
            hdr_lbl.set_halign(Gtk.Align.START)
            hdr_box.append(hdr_lbl)
            hdr.set_child(hdr_box)
            lb.append(hdr)
            self._cat_header_rows[cat_name] = hdr

            # ── Tool rows ──
            for cls in tools:
                name, icon = _TOOL_INFO.get(
                    cls, (cls.__name__, "application-x-executable-symbolic")
                )
                row = Gtk.ListBoxRow()
                row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                row_box.set_margin_start(20)
                row_box.set_margin_end(10)
                row_box.set_margin_top(7)
                row_box.set_margin_bottom(7)
                ric = Gtk.Image.new_from_icon_name(icon)
                ric.set_pixel_size(16)
                ric.add_css_class("accent")
                row_box.append(ric)
                rlbl = Gtk.Label(label=name)
                rlbl.set_halign(Gtk.Align.START)
                row_box.append(rlbl)
                row.set_child(row_box)
                lb.append(row)
                self._row_to_class[row] = cls

        scrolled.set_child(lb)
        sidebar.append(scrolled)
        return sidebar

    # Right panel — stack of full-height tool cards

    def _build_right_panel(self) -> Gtk.Widget:
        self._stack = Gtk.Stack()
        self._stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._stack.set_transition_duration(130)
        self._stack.set_hexpand(True)
        self._stack.set_vexpand(True)

        for cls, card in self._cards.items():
            card.set_vexpand(True)
            card.set_hexpand(True)
            # Small margin so the card floats slightly from the panel edges
            card.set_margin_start(8)
            card.set_margin_end(8)
            card.set_margin_top(8)
            card.set_margin_bottom(8)
            page_name = cls.__name__
            self._class_to_page[cls] = page_name
            self._stack.add_named(card, page_name)

        return self._stack

    # Event handlers

    def _on_row_selected(
        self, _lb: Gtk.ListBox, row: Optional[Gtk.ListBoxRow]
    ) -> None:
        if row is None or not row.get_selectable():
            return
        cls = self._row_to_class.get(row)
        if cls and self._stack and cls in self._class_to_page:
            self._stack.set_visible_child_name(self._class_to_page[cls])

    def _on_search_changed(self, entry: Gtk.SearchEntry) -> None:
        self._search_query = entry.get_text().strip().lower()
        if self._listbox:
            self._listbox.invalidate_filter()
            GLib.idle_add(self._select_first_tool)

    def _filter_row(self, row: Gtk.ListBoxRow) -> bool:
        if not self._search_query:
            return True
        if not row.get_selectable():
            # Show category header only if ≥1 tool in it matches
            cat = next(
                (c for c, hr in self._cat_header_rows.items() if hr is row), None
            )
            if cat is None:
                return True
            return any(
                self._search_query
                in _TOOL_INFO.get(cls, (cls.__name__, ""))[0].lower()
                for cls in self._cat_tool_classes.get(cat, [])
            )
        # Tool row
        cls = self._row_to_class.get(row)
        if cls is None:
            return True
        name, _ = _TOOL_INFO.get(cls, (cls.__name__, ""))
        return self._search_query in name.lower()

    def _select_first_tool(self) -> bool:
        if self._listbox is None:
            return False
        i = 0
        while True:
            row = self._listbox.get_row_at_index(i)
            if row is None:
                break
            if row.get_selectable() and row.get_visible():
                self._listbox.select_row(row)
                break
            i += 1
        return False  # GLib.SOURCE_REMOVE
