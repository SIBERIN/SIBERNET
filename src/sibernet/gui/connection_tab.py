
from __future__ import annotations

import threading
from typing import List, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk

from ..core.connection_monitor import (
    Connection,
    ConnectionMonitor,
    RiskLevel,
    get_dns_config,
    get_routing_table,
)
from ..core.log_exporter import (
    export_connections_csv,
    export_connections_txt,
    export_dns_txt,
    export_routing_txt,
)
from .translation import _

_CSS = b"""
.row-suspicious {
    background-color: alpha(@destructive-color, 0.15);
}
.row-high-recv-q {
    background-color: alpha(@warning-color, 0.15);
}
.row-flood-risk {
    background-color: alpha(@warning-color, 0.20);
}
.risk-badge-suspicious {
    background-color: @destructive-color;
    color: @destructive-fg-color;
    border-radius: 4px;
    padding: 1px 6px;
    font-size: 0.75em;
    font-weight: bold;
}
.risk-badge-warning {
    background-color: @warning-color;
    color: @warning-fg-color;
    border-radius: 4px;
    padding: 1px 6px;
    font-size: 0.75em;
    font-weight: bold;
}
.mono {
    font-family: monospace;
    font-size: 0.9em;
}
"""

def _apply_css() -> None:
    provider = Gtk.CssProvider()
    provider.load_from_data(_CSS)
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(),
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )

# Connection row widget

class _ConnectionRow(Adw.ActionRow):

    def __init__(self, conn: Connection) -> None:
        super().__init__()
        self.add_css_class("compact")
        self.set_activatable(False)

        # Title: proto  state  local → remote
        arrow = "→"
        self.set_title(
            f"<span font_family='monospace'>"
            f"{conn.protocol:<5} {conn.state:<12} "
            f"{conn.local_endpoint}  {arrow}  {conn.remote_endpoint}"
            f"</span>"
        )
        self.set_use_markup(True)

        # Subtitle: process name + risk reason
        sub_parts: list[str] = []
        if conn.process:
            sub_parts.append(f"⚙ {conn.process}")
        if conn.risk_reason:
            sub_parts.append(f"⚠ {conn.risk_reason}")
        if sub_parts:
            self.set_subtitle(" · ".join(sub_parts))

        # Risk badge
        if conn.risk == RiskLevel.SUSPICIOUS:
            badge = Gtk.Label(label=_("SUSPICIOUS"))
            badge.add_css_class("risk-badge-suspicious")
            self.add_suffix(badge)
            self.add_css_class("row-suspicious")
        elif conn.risk in (RiskLevel.HIGH_RECV_Q, RiskLevel.FLOOD_RISK):
            label = _("HIGH RECV-Q") if conn.risk == RiskLevel.HIGH_RECV_Q else _("FLOOD RISK")
            badge = Gtk.Label(label=label)
            badge.add_css_class("risk-badge-warning")
            self.add_suffix(badge)
            self.add_css_class(
                "row-high-recv-q" if conn.risk == RiskLevel.HIGH_RECV_Q else "row-flood-risk"
            )

# Active connections sub-view

class _ConnectionsView(Gtk.Box):

    def __init__(self, parent_tab: "ConnectionTab") -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._parent = parent_tab
        self._connections: List[Connection] = []

        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        toolbar.set_margin_start(12)
        toolbar.set_margin_end(12)
        toolbar.set_margin_top(8)
        toolbar.set_margin_bottom(8)

        # Summary label
        self._summary_label = Gtk.Label(label=_("Loading connections..."))
        self._summary_label.add_css_class("dim-label")
        self._summary_label.set_hexpand(True)
        self._summary_label.set_halign(Gtk.Align.START)
        toolbar.append(self._summary_label)

        # Auto-refresh toggle
        self._refresh_toggle = Gtk.ToggleButton(label=_("Auto-refresh: ") + _("on"))
        self._refresh_toggle.set_active(True)
        self._refresh_toggle.connect("toggled", self._on_autorefresh_toggled)
        toolbar.append(self._refresh_toggle)

        # Manual refresh button
        refresh_btn = Gtk.Button(label=_("Refresh"))
        refresh_btn.set_icon_name("view-refresh-symbolic")
        refresh_btn.connect("clicked", self._on_refresh_clicked)
        toolbar.append(refresh_btn)

        # Export TXT
        export_txt_btn = Gtk.Button(label=_("Export TXT"))
        export_txt_btn.connect("clicked", self._on_export_txt)
        toolbar.append(export_txt_btn)

        # Export CSV
        export_csv_btn = Gtk.Button(label=_("Export CSV"))
        export_csv_btn.connect("clicked", self._on_export_csv)
        toolbar.append(export_csv_btn)

        self.append(toolbar)
        self.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)

        self._list_box = Gtk.ListBox()
        self._list_box.set_selection_mode(Gtk.SelectionMode.NONE)
        self._list_box.add_css_class("boxed-list")
        self._list_box.set_margin_start(12)
        self._list_box.set_margin_end(12)
        self._list_box.set_margin_top(8)
        self._list_box.set_margin_bottom(8)
        scrolled.set_child(self._list_box)

        self.append(scrolled)

    # Public

    def update(self, connections: List[Connection]) -> None:
        self._connections = connections
        self._rebuild_list()
        self._update_summary()

    # Internal

    def _rebuild_list(self) -> None:
        child = self._list_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self._list_box.remove(child)
            child = nxt

        if not self._connections:
            empty = Adw.ActionRow()
            empty.set_title(_("No active connections found."))
            empty.add_css_class("dim-label")
            self._list_box.append(empty)
            return

        for conn in sorted(
            self._connections,
            key=lambda c: (c.risk != RiskLevel.SUSPICIOUS, c.state, c.protocol),
        ):
            self._list_box.append(_ConnectionRow(conn))

    def _update_summary(self) -> None:
        total = len(self._connections)
        suspicious = sum(1 for c in self._connections if c.risk != RiskLevel.NORMAL)
        if suspicious:
            txt = f"{total} connections  ·  ⚠ {suspicious} flagged"
        else:
            txt = f"{total} connections"
        self._summary_label.set_text(txt)

    def _on_autorefresh_toggled(self, toggle: Gtk.ToggleButton) -> None:
        if toggle.get_active():
            toggle.set_label(_("Auto-refresh: ") + _("on"))
            self._parent.start_monitor()
        else:
            toggle.set_label(_("Auto-refresh: ") + _("off"))
            self._parent.stop_monitor()

    def _on_refresh_clicked(self, _btn: Gtk.Button) -> None:
        self._parent.manual_refresh()

    def _on_export_txt(self, _btn: Gtk.Button) -> None:
        if not self._connections:
            return
        self._run_export(export_connections_txt, "txt")

    def _on_export_csv(self, _btn: Gtk.Button) -> None:
        if not self._connections:
            return
        self._run_export(export_connections_csv, "csv")

    def _run_export(self, func, ext: str) -> None:
        window = self.get_root()

        dialog = Gtk.FileDialog()
        dialog.set_title(_("Export connection log"))
        from gi.repository import Gio
        import datetime
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        dialog.set_initial_name(f"connections_{ts}.{ext}")

        filt = Gtk.FileFilter()
        filt.set_name(_("Text files") if ext == "txt" else _("CSV files"))
        filt.add_pattern(f"*.{ext}")
        fl = Gio.ListStore.new(Gtk.FileFilter)
        fl.append(filt)
        dialog.set_filters(fl)
        dialog.set_default_filter(filt)

        connections = list(self._connections)
        dialog.save(window, None, self._on_export_done, (func, connections))

    def _on_export_done(self, dialog, result, user_data):
        func, connections = user_data
        try:
            f = dialog.save_finish(result)
            if f:
                path = func(connections, f.get_path())
                self._show_success(_("Connections snapshot exported to:") + f"\n{path}")
        except Exception as exc:
            if "cancelled" not in str(exc).lower():
                self._show_error(_("Failed to export connection log") + f": {exc}")

    def _show_success(self, msg: str) -> None:
        window = self.get_root()
        d = Adw.AlertDialog(heading=_("Export Successful"), body=msg)
        d.add_response("ok", _("OK"))
        d.set_default_response("ok")
        d.set_close_response("ok")
        d.present(window)

    def _show_error(self, msg: str) -> None:
        window = self.get_root()
        d = Adw.AlertDialog(heading=_("Error"), body=msg)
        d.add_response("ok", _("OK"))
        d.set_default_response("ok")
        d.set_close_response("ok")
        d.present(window)

# Routing table sub-view

class _RoutingView(Gtk.Box):

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._text = ""

        # Toolbar
        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        toolbar.set_margin_start(12)
        toolbar.set_margin_end(12)
        toolbar.set_margin_top(8)
        toolbar.set_margin_bottom(8)

        lbl = Gtk.Label(label=_("Routing Table"))
        lbl.add_css_class("title-4")
        lbl.set_hexpand(True)
        lbl.set_halign(Gtk.Align.START)
        toolbar.append(lbl)

        refresh_btn = Gtk.Button(label=_("Refresh"))
        refresh_btn.set_icon_name("view-refresh-symbolic")
        refresh_btn.connect("clicked", lambda _: self._load())
        toolbar.append(refresh_btn)

        copy_btn = Gtk.Button(label=_("Copy"))
        copy_btn.set_icon_name("edit-copy-symbolic")
        copy_btn.connect("clicked", self._on_copy)
        toolbar.append(copy_btn)

        export_btn = Gtk.Button(label=_("Export TXT"))
        export_btn.connect("clicked", self._on_export)
        toolbar.append(export_btn)

        self.append(toolbar)
        self.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        # Text view
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)
        scrolled.set_margin_start(12)
        scrolled.set_margin_end(12)
        scrolled.set_margin_top(8)
        scrolled.set_margin_bottom(8)

        self._text_view = Gtk.TextView()
        self._text_view.set_editable(False)
        self._text_view.set_cursor_visible(False)
        self._text_view.add_css_class("mono")
        self._text_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        scrolled.set_child(self._text_view)
        self.append(scrolled)

        GLib.idle_add(self._load)

    def _load(self) -> None:
        self._set_text(_("Loading routing table..."))

        def worker():
            text = get_routing_table()
            GLib.idle_add(self._set_text, text)

        threading.Thread(target=worker, daemon=True).start()

    def _set_text(self, text: str) -> None:
        self._text = text
        self._text_view.get_buffer().set_text(text)

    def _on_copy(self, _btn) -> None:
        if self._text:
            display = Gdk.Display.get_default()
            if display:
                display.get_clipboard().set(self._text)

    def _on_export(self, _btn) -> None:
        if not self._text:
            return
        window = self.get_root()
        dialog = Gtk.FileDialog()
        dialog.set_title(_("Export routing table"))
        import datetime
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        dialog.set_initial_name(f"routing_{ts}.txt")

        from gi.repository import Gio
        filt = Gtk.FileFilter()
        filt.set_name(_("Text files"))
        filt.add_pattern("*.txt")
        fl = Gio.ListStore.new(Gtk.FileFilter)
        fl.append(filt)
        dialog.set_filters(fl)
        dialog.set_default_filter(filt)

        text = self._text
        dialog.save(window, None, self._on_export_done, text)

    def _on_export_done(self, dialog, result, text):
        try:
            f = dialog.save_finish(result)
            if f:
                path = export_routing_txt(text, f.get_path())
                window = self.get_root()
                d = Adw.AlertDialog(
                    heading=_("Export Successful"),
                    body=_("Routing table exported to:") + f"\n{path}",
                )
                d.add_response("ok", _("OK"))
                d.set_close_response("ok")
                d.present(window)
        except Exception as exc:
            if "cancelled" not in str(exc).lower():
                window = self.get_root()
                d = Adw.AlertDialog(heading=_("Error"),
                                    body=_("Failed to export routing table") + f": {exc}")
                d.add_response("ok", _("OK"))
                d.set_close_response("ok")
                d.present(window)

# DNS sub-view

class _DNSView(Gtk.Box):

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._text = ""

        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        toolbar.set_margin_start(12)
        toolbar.set_margin_end(12)
        toolbar.set_margin_top(8)
        toolbar.set_margin_bottom(8)

        lbl = Gtk.Label(label=_("DNS Configuration"))
        lbl.add_css_class("title-4")
        lbl.set_hexpand(True)
        lbl.set_halign(Gtk.Align.START)
        toolbar.append(lbl)

        refresh_btn = Gtk.Button(label=_("Refresh"))
        refresh_btn.set_icon_name("view-refresh-symbolic")
        refresh_btn.connect("clicked", lambda _: self._load())
        toolbar.append(refresh_btn)

        copy_btn = Gtk.Button(label=_("Copy"))
        copy_btn.set_icon_name("edit-copy-symbolic")
        copy_btn.connect("clicked", self._on_copy)
        toolbar.append(copy_btn)

        self.append(toolbar)
        self.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)
        scrolled.set_margin_start(12)
        scrolled.set_margin_end(12)
        scrolled.set_margin_top(8)
        scrolled.set_margin_bottom(8)

        self._text_view = Gtk.TextView()
        self._text_view.set_editable(False)
        self._text_view.set_cursor_visible(False)
        self._text_view.add_css_class("mono")
        self._text_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        scrolled.set_child(self._text_view)
        self.append(scrolled)

        GLib.idle_add(self._load)

    def _load(self) -> None:
        self._set_text(_("Loading DNS configuration..."))

        def worker():
            text = get_dns_config()
            GLib.idle_add(self._set_text, text)

        threading.Thread(target=worker, daemon=True).start()

    def _set_text(self, text: str) -> None:
        self._text = text
        self._text_view.get_buffer().set_text(text)

    def _on_copy(self, _btn) -> None:
        if self._text:
            display = Gdk.Display.get_default()
            if display:
                display.get_clipboard().set(self._text)

# Top-level ConnectionTab widget (added to the main window stack)

class ConnectionTab(Gtk.Box):

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        _apply_css()

        self._monitor = ConnectionMonitor(callback=self._on_connections_updated)

        self._stack = Adw.ViewStack()

        self._conn_view = _ConnectionsView(parent_tab=self)
        self._stack.add_titled_with_icon(
            self._conn_view,
            "connections",
            _("Active Connections"),
            "view-refresh-symbolic",
        )

        self._routing_view = _RoutingView()
        self._stack.add_titled_with_icon(
            self._routing_view,
            "routing",
            _("Routing Table"),
            "network-wired-symbolic",
        )

        self._dns_view = _DNSView()
        self._stack.add_titled_with_icon(
            self._dns_view,
            "dns",
            _("DNS Configuration"),
            "preferences-system-symbolic",
        )

        switcher_bar = Adw.ViewSwitcherBar()
        switcher_bar.set_stack(self._stack)
        switcher_bar.set_reveal(True)

        self.append(self._stack)
        self.append(switcher_bar)

    # Monitor lifecycle (called by _ConnectionsView and by main_window)

    def start_monitoring(self) -> None:
        self._monitor.start()

    def stop_monitoring(self) -> None:
        self._monitor.stop()

    def start_monitor(self) -> None:
        self._monitor.start()

    def stop_monitor(self) -> None:
        self._monitor.stop()

    def manual_refresh(self) -> None:
        def worker():
            conns = self._monitor.fetch_now()
            GLib.idle_add(self._conn_view.update, conns)

        threading.Thread(target=worker, daemon=True).start()

    def cleanup(self) -> None:
        self._monitor.stop()

    # Callback from ConnectionMonitor (background thread → schedule to GUI)

    def _on_connections_updated(self, connections: List[Connection]) -> None:
        GLib.idle_add(self._conn_view.update, connections)
