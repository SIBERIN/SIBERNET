import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gdk, GLib, Gio, Gtk

import threading
import webbrowser
import subprocess
from typing import List, Optional

from ..core.scanner import NetworkScanner, ScanResult
from ..core.services import ServiceInfo
from ..core.config import ConfigManager
from ..core.network_diagnostics import (
    NetworkDiagnostics,
    DiagnosticStep,
    DiagnosticStatus,
)
from ..core.wol import WakeOnLan
from .components import ScanResultsView, LoadingView
from .welcome_screen import WelcomeScreen
from .wifi_analyzer import WiFiAnalyzerView
from .connection_tab import ConnectionTab
from .tools_tab import ToolsTab
from .translation import _, get_language, set_language, LANG_EN, LANG_ID
from ..utils.pdf_exporter import PDFExporter

def _register_app_icon() -> None:
    from pathlib import Path
    _root = Path(__file__).resolve().parents[3]
    candidates = [
        _root / "usr/share/icons/hicolor/scalable/apps/sibernet.svg",
        Path("/usr/share/icons/hicolor/scalable/apps/sibernet.svg"),
        Path("/usr/local/share/icons/hicolor/scalable/apps/sibernet.svg"),
        _root / "usr/share/icons/hicolor/256x256/apps/sibernet.png",
        Path("/usr/share/icons/hicolor/256x256/apps/sibernet.png"),
    ]

    display = Gdk.Display.get_default()
    if display is None:
        return

    theme = Gtk.IconTheme.get_for_display(display)
    for p in candidates:
        if p.exists():
            theme.add_search_path(str(p.parent.parent.parent.parent))
            break

class NetworkScannerApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id="id.siberin.sibernet")
        self.window: Optional[Adw.ApplicationWindow] = None
        self.scanner: Optional[NetworkScanner] = None
        self.config_manager = ConfigManager()
        self.current_results: List[ScanResult] = []
        self.scanning_thread: Optional[threading.Thread] = None

    def do_activate(self) -> None:
        if not self.window:
            _register_app_icon()
            self.window = self._create_main_window()
        self.window.present()
        if WelcomeScreen.should_show_on_startup(self.config_manager):
            self.window.connect("notify::is-active", self._on_window_ready_for_welcome)

    def _on_window_ready_for_welcome(self, window, *args) -> None:
        if window.get_mapped():
            window.disconnect_by_func(self._on_window_ready_for_welcome)
            GLib.idle_add(
                lambda: WelcomeScreen.show_welcome(self.window, self.config_manager)
            )

    def _create_main_window(self) -> Adw.ApplicationWindow:
        window = Adw.ApplicationWindow(application=self)
        window.set_title(_("SIBERNET — SIBERIN Network Explorer"))
        window.set_default_size(1100, 700)
        window.set_icon_name("sibernet")
        window.connect("destroy", self._on_window_destroy)

        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        header_bar = Adw.HeaderBar()
        header_bar.set_hexpand(True)

        self.tab_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.tab_box.add_css_class("linked")
        self.tab_box.set_halign(Gtk.Align.CENTER)

        tab_defs = [
            ("diagnostics", _("Diagnostics")),
            ("devices",     _("Find Devices")),
            ("wifi",        _("WiFi Analyzer")),
            ("connections", _("Connections")),
            ("tools",       _("Tools")),
            ("settings",    _("Settings")),
        ]
        self.tab_buttons: dict[str, Gtk.Button] = {}
        for tab_id, label in tab_defs:
            btn = Gtk.Button(label=label)
            btn.connect("clicked", self._on_tab_clicked, tab_id)
            self.tab_box.append(btn)
            self.tab_buttons[tab_id] = btn

        self.tab_buttons["diagnostics"].add_css_class("suggested-action")
        header_bar.set_title_widget(self.tab_box)

        # Menu button
        menu_button = Gtk.MenuButton()
        menu_button.set_icon_name("open-menu-symbolic")
        menu_button.set_tooltip_text(_("Menu"))

        menu_model = Gio.Menu()
        menu_model.append(_("Show Welcome Screen"), "app.welcome")
        menu_model.append(_("About"),               "app.about")
        menu_model.append(_("Quit"),                "app.quit")
        menu_button.set_menu_model(menu_model)
        header_bar.pack_end(menu_button)

        main_box.append(header_bar)

        self.content_stack = Gtk.Stack()
        self.content_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.content_stack.set_transition_duration(300)

        self.diagnostics_view = self._create_diagnostics_tab()
        self.content_stack.add_named(self.diagnostics_view, "diagnostics")

        self.scanner_view = self._create_scanner_tab()
        self.content_stack.add_named(self.scanner_view, "devices")

        self.wifi_view = WiFiAnalyzerView()
        self.content_stack.add_named(self.wifi_view, "wifi")

        self.connection_tab = ConnectionTab()
        self.content_stack.add_named(self.connection_tab, "connections")

        self.tools_tab = ToolsTab()
        self.content_stack.add_named(self.tools_tab, "tools")

        self.settings_view = self._create_settings_view()
        self.content_stack.add_named(self.settings_view, "settings")

        main_box.append(self.content_stack)
        window.set_content(main_box)

        self._create_actions()
        self.current_tab = "diagnostics"
        return window

    # Application actions

    def _create_actions(self) -> None:
        for name, handler in (
            ("welcome", self.on_welcome),
            ("about",   self.on_about),
            ("quit",    self.on_quit),
        ):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", handler)
            self.add_action(action)
        self.set_accels_for_action("app.quit", ["<Ctrl>q"])

    # Tab navigation

    def _on_tab_clicked(self, _btn: Gtk.Button, tab_name: str) -> None:
        self.activate_tab(tab_name)

    def activate_tab(self, tab_name: str) -> None:
        for name, btn in self.tab_buttons.items():
            if name == tab_name:
                btn.add_css_class("suggested-action")
            else:
                btn.remove_css_class("suggested-action")

        # WiFi monitoring lifecycle
        if hasattr(self, "wifi_view"):
            if tab_name == "wifi":
                self.wifi_view.start_monitoring()
            else:
                self.wifi_view.stop_monitoring()

        # Connection monitor lifecycle
        if hasattr(self, "connection_tab"):
            if tab_name == "connections":
                self.connection_tab.start_monitoring()
            else:
                self.connection_tab.stop_monitoring()

        self.content_stack.set_visible_child_name(tab_name)
        self.current_tab = tab_name

    # Diagnostics tab

    def _create_diagnostics_tab(self) -> Gtk.Widget:
        self.diagnostics_stack = Gtk.Stack()
        self.diagnostics_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.diagnostics_stack.set_transition_duration(300)
        self.diagnostics_stack.add_named(self._create_diagnostics_welcome(), "welcome")
        self.diagnostics_stack.add_named(self._create_diagnostics_running(), "running")
        self.diagnostics_stack.set_visible_child_name("welcome")
        return self.diagnostics_stack

    def _create_diagnostics_welcome(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_valign(Gtk.Align.CENTER)
        box.set_margin_start(40)
        box.set_margin_end(40)
        box.set_margin_top(60)
        box.set_margin_bottom(60)

        header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        header.set_halign(Gtk.Align.CENTER)
        header.set_margin_bottom(32)

        icon = Gtk.Image.new_from_icon_name("network-wireless-signal-excellent-symbolic")
        icon.set_pixel_size(64)
        icon.add_css_class("accent")
        header.append(icon)

        subtitle = Gtk.Label(label=_("Quickly check network for common issues."))
        subtitle.add_css_class("title-4")
        subtitle.add_css_class("dim-label")
        subtitle.set_halign(Gtk.Align.CENTER)
        subtitle.set_wrap(True)
        subtitle.set_max_width_chars(60)
        header.append(subtitle)

        box.append(header)

        btn = Gtk.Button(label=_("Start Diagnostics"))
        btn.add_css_class("suggested-action")
        btn.set_size_request(160, 40)
        btn.set_halign(Gtk.Align.CENTER)
        btn.connect("clicked", self._on_start_diagnostics)
        box.append(btn)
        return box

    def _create_diagnostics_running(self) -> Gtk.Widget:
        container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        container.set_vexpand(True)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)

        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        main_box.set_margin_start(24)
        main_box.set_margin_end(24)
        main_box.set_margin_top(32)
        main_box.set_margin_bottom(24)
        scrolled.set_child(main_box)

        main_box.append(self._create_diag_header())
        main_box.append(self._create_diag_progress())
        self.diagnostics_group = Adw.PreferencesGroup()
        main_box.append(self.diagnostics_group)

        container.append(scrolled)
        container.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))
        container.append(self._create_diag_footer())
        return container

    def _create_diag_header(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_halign(Gtk.Align.CENTER)

        self.subtitle_label = Gtk.Label(
            label=_("Analyzing your network connection step by step")
        )
        self.subtitle_label.add_css_class("title-4")
        self.subtitle_label.add_css_class("dim-label")
        self.subtitle_label.set_halign(Gtk.Align.CENTER)
        box.append(self.subtitle_label)

        self.summary_label = Gtk.Label()
        self.summary_label.set_halign(Gtk.Align.CENTER)
        self.summary_label.add_css_class("title-4")
        self.summary_label.set_wrap(True)
        self.summary_label.set_visible(False)
        box.append(self.summary_label)
        return box

    def _create_diag_progress(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        box.set_halign(Gtk.Align.CENTER)

        self.diagnostics_progress = Gtk.ProgressBar()
        self.diagnostics_progress.set_size_request(300, -1)
        self.diagnostics_progress.set_show_text(True)
        self.diagnostics_progress.set_text("0 %")
        self.diagnostics_progress.set_fraction(0.0)
        box.append(self.diagnostics_progress)

        status_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        status_box.set_halign(Gtk.Align.CENTER)

        self.diagnostics_spinner = Gtk.Spinner()
        self.diagnostics_spinner.set_size_request(16, 16)
        self.diagnostics_spinner.set_visible(False)
        status_box.append(self.diagnostics_spinner)

        self.progress_status_label = Gtk.Label(label=_("Preparing diagnostics..."))
        self.progress_status_label.add_css_class("dim-label")
        status_box.append(self.progress_status_label)

        box.append(status_box)
        return box

    def _create_diag_footer(self) -> Gtk.Widget:
        footer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        footer.set_margin_start(24)
        footer.set_margin_end(24)
        footer.set_margin_top(8)
        footer.set_margin_bottom(8)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        btn_box.set_halign(Gtk.Align.CENTER)

        back_btn = Gtk.Button(label=_("← Back"))
        back_btn.connect("clicked", self._on_back_to_diag_welcome)
        btn_box.append(back_btn)

        self.copy_diagnostics_button = Gtk.Button(label=_("Copy All"))
        self.copy_diagnostics_button.connect("clicked", self._on_copy_all_diagnostics)
        self.copy_diagnostics_button.set_sensitive(False)
        btn_box.append(self.copy_diagnostics_button)

        self.export_diagnostics_button = Gtk.Button(label=_("Export PDF"))
        self.export_diagnostics_button.connect("clicked", self._on_export_diagnostics_pdf)
        self.export_diagnostics_button.set_sensitive(False)
        btn_box.append(self.export_diagnostics_button)

        self.run_again_button = Gtk.Button(label=_("Run Again"))
        self.run_again_button.add_css_class("suggested-action")
        self.run_again_button.connect("clicked", self._on_run_diagnostics_again)
        self.run_again_button.set_sensitive(False)
        btn_box.append(self.run_again_button)

        footer.append(btn_box)
        return footer

    # Scanner tab

    def _create_scanner_tab(self) -> Gtk.Widget:
        self.scanner_stack = Gtk.Stack()
        self.scanner_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.scanner_stack.set_transition_duration(300)
        self.scanner_stack.add_named(self._create_scan_setup(), "setup")

        self.results_view = ScanResultsView(
            self._on_open_service,
            self._on_scan_again,
            self._on_export_pdf,
            self._on_back_to_scan_setup,
        )
        self.scanner_stack.add_named(self.results_view, "results")
        self.scanner_stack.add_named(self._create_scanning_view(), "scanning")
        self.scanner_stack.set_visible_child_name("setup")
        return self.scanner_stack

    def _create_scan_setup(self) -> Gtk.Widget:
        container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        container.set_valign(Gtk.Align.CENTER)
        container.set_margin_start(40)
        container.set_margin_end(40)
        container.set_margin_top(60)
        container.set_margin_bottom(60)

        header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        header.set_halign(Gtk.Align.CENTER)
        icon = Gtk.Image.new_from_icon_name("network-workgroup-symbolic")
        icon.set_pixel_size(64)
        icon.add_css_class("accent")
        header.append(icon)
        sub = Gtk.Label(label=_("Scan your network to find devices and services."))
        sub.add_css_class("title-4")
        sub.add_css_class("dim-label")
        sub.set_wrap(True)
        sub.set_justify(Gtk.Justification.CENTER)
        header.append(sub)
        container.append(header)

        self.range_row = Adw.EntryRow()
        self.range_row.set_title(_("Network Range"))
        self.range_row.set_show_apply_button(False)
        self.range_row.add_css_class("card")
        self.range_row.set_halign(Gtk.Align.CENTER)
        self.range_row.set_size_request(360, -1)

        if not self.scanner:
            self.scanner = NetworkScanner(config_manager=self.config_manager)

        def _detect():
            try:
                detected = self.scanner.get_local_network_range()
            except Exception:
                detected = ""
            if detected:
                GLib.idle_add(self.range_row.set_text, detected)

        threading.Thread(target=_detect, daemon=True).start()

        auto_btn = Gtk.Button()
        auto_btn.set_icon_name("find-location-symbolic")
        auto_btn.add_css_class("flat")
        auto_btn.connect("clicked", self._on_auto_detect)
        self.range_row.add_suffix(auto_btn)
        container.append(self.range_row)

        scan_btn = Gtk.Button(label=_("Start Scan"))
        scan_btn.add_css_class("suggested-action")
        scan_btn.set_size_request(160, 40)
        scan_btn.set_halign(Gtk.Align.CENTER)
        scan_btn.connect("clicked", self._on_scan_button_clicked)
        container.append(scan_btn)
        return container

    def _create_scanning_view(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        top = Gtk.Box()
        top.set_vexpand(True)
        box.append(top)
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        content.set_halign(Gtk.Align.CENTER)
        content.set_margin_start(60)
        content.set_margin_end(60)
        self.loading_view = LoadingView()
        content.append(self.loading_view)
        box.append(content)
        bottom = Gtk.Box()
        bottom.set_vexpand(True)
        box.append(bottom)
        return box

    # Settings tab (delegates to ConfigurationView)

    def _create_settings_view(self) -> Gtk.Widget:
        from .config_view import ConfigurationView
        return ConfigurationView(self.window, self.config_manager)

    # Diagnostic event handlers

    def _on_start_diagnostics(self, _btn: Gtk.Button) -> None:
        self.diagnostics_stack.set_visible_child_name("running")
        self._run_network_diagnostics()

    def _on_back_to_diag_welcome(self, _btn: Gtk.Button) -> None:
        self.diagnostics_stack.set_visible_child_name("welcome")

    def _on_run_diagnostics_again(self, _btn: Gtk.Button) -> None:
        self._run_network_diagnostics()

    def _run_network_diagnostics(self) -> None:
        self._clear_diagnostics_steps()
        self.diagnostics_progress.set_fraction(0.0)
        self.diagnostics_progress.set_text("0 %")
        self.run_again_button.set_sensitive(False)
        self.export_diagnostics_button.set_sensitive(False)
        self.copy_diagnostics_button.set_sensitive(False)
        self.progress_status_label.set_text(_("Preparing diagnostics..."))
        self.progress_status_label.set_css_classes(["dim-label"])
        self.diagnostics_spinner.stop()
        self.diagnostics_spinner.set_visible(False)
        self.subtitle_label.set_visible(True)
        self.summary_label.set_visible(False)

        self.diagnostics = NetworkDiagnostics()
        self._create_diagnostic_step_rows()
        self.diagnostics.run_diagnostics(
            progress_callback=self._on_diagnostic_step_update,
            completion_callback=self._on_diagnostics_complete,
        )

    def _clear_diagnostics_steps(self) -> None:
        if hasattr(self, "step_rows"):
            for row in self.step_rows.values():
                self.diagnostics_group.remove(row)
            self.step_rows.clear()

    def _create_diagnostic_step_rows(self) -> None:
        self.step_rows: dict[int, Adw.ActionRow] = {}
        if not hasattr(self.diagnostics, "steps") or not self.diagnostics.steps:
            self.diagnostics.steps = self.diagnostics.create_diagnostic_steps()

        for i, step in enumerate(self.diagnostics.steps):
            row = Adw.ActionRow()
            row.add_css_class("compact")
            row.set_title(step.name)
            row.set_subtitle(step.description)

            status_icon = Gtk.Image.new_from_icon_name("content-loading-symbolic")
            status_icon.add_css_class("dim-label")
            row.add_prefix(status_icon)

            suffix = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            suffix.set_valign(Gtk.Align.CENTER)

            status_label = Gtk.Label(label=_("Waiting..."))
            status_label.add_css_class("caption")
            status_label.add_css_class("dim-label")
            suffix.append(status_label)

            copy_btn = Gtk.Button()
            copy_btn.set_icon_name("edit-copy-symbolic")
            copy_btn.set_tooltip_text(_("Copy step details"))
            copy_btn.add_css_class("flat")
            copy_btn.set_visible(False)
            copy_btn.connect(
                "clicked",
                lambda _b, idx=i: self._copy_step_by_index(idx),
            )
            suffix.append(copy_btn)
            row.add_suffix(suffix)

            row.status_icon = status_icon
            row.status_label = status_label
            row.copy_button = copy_btn
            row.step = step
            self.step_rows[i] = row
            self.diagnostics_group.add(row)

    def _on_diagnostic_step_update(self, step: DiagnosticStep) -> None:
        GLib.idle_add(self._update_step_ui, step)

    def _update_step_ui(self, step: DiagnosticStep) -> None:
        step_index = next(
            (i for i, s in enumerate(self.diagnostics.steps) if s.name == step.name),
            None,
        )
        if step_index is None or step_index not in self.step_rows:
            return

        row = self.step_rows[step_index]
        running = [s for s in self.diagnostics.steps if s.status == DiagnosticStatus.RUNNING]

        # Progress status label
        if step.status == DiagnosticStatus.RUNNING:
            txt = (_("Running: ") + step.name) if len(running) == 1 else (
                _("Running: ") + str(len(running)) + " " + _("tests")
            )
            self.progress_status_label.set_text(txt)
            self.diagnostics_spinner.set_visible(True)
            self.diagnostics_spinner.start()
        elif step.status in (DiagnosticStatus.PASSED, DiagnosticStatus.FAILED):
            if not running:
                label = _("Completed: ") if step.status == DiagnosticStatus.PASSED else _("Failed: ")
                self.progress_status_label.set_text(label + step.name)

        # Row icon + label
        _STATUS_MAP = {
            DiagnosticStatus.RUNNING: ("content-loading-symbolic",  "accent",   _("Running...")),
            DiagnosticStatus.PASSED:  ("emblem-ok-symbolic",        "success",  ""),
            DiagnosticStatus.FAILED:  ("dialog-error-symbolic",     "error",    _("✗ Failed")),
            DiagnosticStatus.WARNING: ("dialog-warning-symbolic",   "warning",  _("⚠ Warning")),
        }
        if step.status in _STATUS_MAP:
            icon_name, css, label_text = _STATUS_MAP[step.status]
            row.status_icon.set_from_icon_name(icon_name)
            row.status_icon.set_css_classes([css])
            row.status_label.set_text(label_text)
            row.status_label.set_css_classes([css] if label_text else ["dim-label"])

        # Subtitle
        if step.details:
            row.set_subtitle(f"{step.description} • {step.details}")
        elif getattr(step, "troubleshooting_tip", "") and step.status == DiagnosticStatus.FAILED:
            row.set_subtitle(f"{step.description} • {step.troubleshooting_tip}")

        # Copy button visibility
        if hasattr(row, "copy_button"):
            row.copy_button.set_visible(
                bool(step.details) and step.status in (
                    DiagnosticStatus.PASSED, DiagnosticStatus.FAILED, DiagnosticStatus.WARNING
                )
            )

        # Progress bar
        done = sum(
            1 for s in self.diagnostics.steps
            if s.status in (DiagnosticStatus.PASSED, DiagnosticStatus.FAILED, DiagnosticStatus.WARNING)
        )
        frac = done / len(self.diagnostics.steps)
        self.diagnostics_progress.set_fraction(frac)
        self.diagnostics_progress.set_text(f"{int(frac * 100)} %")

    def _on_diagnostics_complete(self, steps: List[DiagnosticStep]) -> None:
        GLib.idle_add(self._update_diagnostics_complete_ui, steps)

    def _update_diagnostics_complete_ui(self, steps: List[DiagnosticStep]) -> None:
        self.diagnostics_spinner.stop()
        self.diagnostics_spinner.set_visible(False)
        self.diagnostics_progress.set_fraction(1.0)
        self.diagnostics_progress.set_text("100 %")
        self.subtitle_label.set_visible(False)
        self.run_again_button.set_sensitive(True)
        self.export_diagnostics_button.set_sensitive(True)
        self.copy_diagnostics_button.set_sensitive(True)

        failed = sum(1 for s in steps if s.status == DiagnosticStatus.FAILED)
        warnings = sum(1 for s in steps if s.status == DiagnosticStatus.WARNING)

        if failed == 0 and warnings == 0:
            self.progress_status_label.set_text(_("✓ All diagnostics completed successfully!"))
            self.progress_status_label.set_css_classes(["success"])
            self.summary_label.set_text(_("All checks passed! Your network is healthy 😊"))
            self.summary_label.set_css_classes(["success"])
        elif failed == 0:
            self.progress_status_label.set_text(
                _("✓ Completed with ") + f"{warnings} " + _("warning(s)")
            )
            self.progress_status_label.set_css_classes(["warning"])
            self.summary_label.set_text(
                _("Completed with ") + f"{warnings} " + _("warning(s). Network looks okay.")
            )
            self.summary_label.set_css_classes(["warning"])
        else:
            self.progress_status_label.set_text(
                _("✗ Completed with") + f" {failed} " + _("failure(s)")
            )
            self.progress_status_label.set_css_classes(["error"])
            self.summary_label.set_text(
                str(failed) + _(" issue(s) detected. Review steps below.")
            )
            self.summary_label.set_css_classes(["error"])

        self.summary_label.set_visible(True)

    # Scan event handlers

    def _on_auto_detect(self, button: Gtk.Button) -> None:
        if not self.scanner:
            self.scanner = NetworkScanner(config_manager=self.config_manager)
        button.set_sensitive(False)

        def worker():
            try:
                rng = self.scanner.get_local_network_range()
            except Exception:
                rng = ""
            GLib.idle_add(lambda: (self.range_row.set_text(rng) if rng else None,
                                   button.set_sensitive(True)))

        threading.Thread(target=worker, daemon=True).start()

    def _on_scan_button_clicked(self, _btn: Gtk.Button) -> None:
        rng = self.range_row.get_text().strip()
        if not rng:
            self._show_error(_("Please enter a network range to scan"))
            return
        self.start_scan(rng)

    def start_scan(self, network_range: str) -> None:
        self.current_network_range = network_range
        self.activate_tab("devices")
        if self.scanner:
            self.scanner.stop_scan()
        if self.scanning_thread and self.scanning_thread.is_alive():
            self.scanning_thread.join(timeout=2.0)
        self.scanner_stack.set_visible_child_name("scanning")
        self.scanner = NetworkScanner(
            progress_callback=self._on_scan_progress,
            config_manager=self.config_manager,
        )
        self.scanning_thread = threading.Thread(
            target=self._scan_worker, args=(network_range,), daemon=True
        )
        self.scanning_thread.start()

    def _scan_worker(self, network_range: str) -> None:
        try:
            results = self.scanner.scan_network(network_range)
            GLib.idle_add(self._on_scan_completed, results)
        except Exception as exc:
            GLib.idle_add(self._on_scan_error, str(exc))

    def _on_scan_progress(self, message: str, percentage: float) -> None:
        GLib.idle_add(self.loading_view.update_progress, message, percentage)

    def _on_scan_completed(self, results: List[ScanResult]) -> None:
        self.current_results = results
        self.results_view.display_results(results)
        self.scanner_stack.set_visible_child_name("results")

    def _on_scan_error(self, error_message: str) -> None:
        self._show_error(_("Scan failed") + f": {error_message}")
        self.scanner = None
        self.scanning_thread = None
        self.scanner_stack.set_visible_child_name("setup")

    def _on_scan_again(self) -> None:
        rng = getattr(self, "current_network_range", None)
        if rng:
            self.start_scan(rng)
        else:
            self.scanner_stack.set_visible_child_name("setup")

    def _on_back_to_scan_setup(self) -> None:
        self.scanner_stack.set_visible_child_name("setup")

    def _on_open_service(self, ip: str, service: ServiceInfo) -> None:
        try:
            method = service.access_method
            if method in ("http", "https"):
                webbrowser.open(f"{method}://{ip}:{service.port}")
            elif method == "ssh":
                self._show_ssh_dialog(ip, service.port)
            elif method in ("smb", "ftp"):
                subprocess.Popen(
                    ["xdg-open", f"{method}://{ip}"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
            elif method == "sftp":
                self._show_ssh_dialog(ip, service.port)
        except Exception as exc:
            self._show_error(_("Failed to open service") + f": {exc}")

    # SSH / SFTP dialog

    def _show_ssh_dialog(self, ip: str, port: int = 22) -> None:
        dialog = Adw.AlertDialog.new("SSH/SFTP Connection", f"Connect to {ip}:{port}")

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        content.set_margin_start(12)
        content.set_margin_end(12)
        content.set_margin_top(12)
        content.set_margin_bottom(12)

        lbl = Gtk.Label(label=_("Username:"))
        lbl.set_halign(Gtk.Align.START)
        content.append(lbl)

        entry = Gtk.Entry()
        entry.set_placeholder_text(_("Enter username (e.g., root, admin, pi)"))
        entry.set_text("root")
        content.append(entry)

        type_lbl = Gtk.Label(label=_("Connection Type:"))
        type_lbl.set_halign(Gtk.Align.START)
        type_lbl.set_margin_top(8)
        content.append(type_lbl)

        ssh_radio = Gtk.CheckButton.new_with_label(_("SSH Terminal (command line access)"))
        sftp_radio = Gtk.CheckButton.new_with_label(_("SFTP Files (file manager access)"))
        sftp_radio.set_group(ssh_radio)
        ssh_radio.set_active(True)
        content.append(ssh_radio)
        content.append(sftp_radio)

        dialog.set_extra_child(content)
        dialog.add_response("cancel",  _("Cancel"))
        dialog.add_response("connect", _("Connect"))
        dialog.set_response_appearance("connect", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_close_response("cancel")

        def on_response(dlg, response):
            if response == "connect":
                user = entry.get_text().strip() or "root"
                if ssh_radio.get_active():
                    self._open_ssh_terminal(ip, port, user)
                else:
                    self._open_sftp(ip, port, user)

        dialog.connect("response", on_response)
        entry.grab_focus()
        dialog.present(self.window)

    def _open_ssh_terminal(self, ip: str, port: int, user: str) -> None:
        terminals = [
            ["konsole", "-e", "ssh", f"{user}@{ip}", "-p", str(port)],
            ["ptyxis",  "--",  "ssh", f"{user}@{ip}", "-p", str(port)],
            ["gnome-terminal", "--", "ssh", f"{user}@{ip}", "-p", str(port)],
            ["tilix",   "-e",  "ssh", f"{user}@{ip}", "-p", str(port)],
            ["xfce4-terminal", "-e", f"ssh {user}@{ip} -p {port}"],
            ["xterm",   "-e",  f"ssh {user}@{ip} -p {port}"],
        ]
        for cmd in terminals:
            try:
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
            except FileNotFoundError:
                continue
        # Fallback: SFTP via xdg-open
        subprocess.Popen(
            ["xdg-open", f"sftp://{user}@{ip}:{port}"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

    def _open_sftp(self, ip: str, port: int, user: str) -> None:
        url = f"sftp://{user}@{ip}" if port == 22 else f"sftp://{user}@{ip}:{port}"
        subprocess.Popen(
            ["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )

    # PDF export

    def _on_export_pdf(self, results: List[ScanResult]) -> None:
        self._open_save_dialog(
            title=_("Save PDF Report"),
            default_name="network_scan_report",
            callback=self._on_scan_pdf_save_done,
            user_data=(PDFExporter(), results),
        )

    def _on_scan_pdf_save_done(self, dialog, result, user_data) -> None:
        exporter, results = user_data
        try:
            f = dialog.save_finish(result)
            if f:
                rng = getattr(self, "current_network_range", _("Unknown"))
                path = exporter.export_to_pdf(results, f.get_path(), rng)
                self._show_pdf_success(path)
        except Exception as exc:
            if "cancelled" not in str(exc).lower():
                self._show_error(_("Failed to save PDF") + f": {exc}")

    def _on_export_diagnostics_pdf(self, _btn: Gtk.Button) -> None:
        if not hasattr(self, "diagnostics") or not self.diagnostics.steps:
            self._show_error(_("No diagnostics results to export"))
            return
        self._open_save_dialog(
            title=_("Save Diagnostics PDF Report"),
            default_name="network_diagnostics_report",
            callback=self._on_diag_pdf_save_done,
            user_data=(PDFExporter(), list(self.diagnostics.steps)),
        )

    def _on_diag_pdf_save_done(self, dialog, result, user_data) -> None:
        exporter, steps = user_data
        try:
            f = dialog.save_finish(result)
            if f:
                path = exporter.export_diagnostics_to_pdf(steps, f.get_path())
                self._show_pdf_success(path)
        except Exception as exc:
            if "cancelled" not in str(exc).lower():
                self._show_error(_("Failed to save PDF") + f": {exc}")

    def _open_save_dialog(self, title: str, default_name: str, callback, user_data) -> None:
        from datetime import datetime
        ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        dialog = Gtk.FileDialog()
        dialog.set_title(title)
        dialog.set_initial_name(f"{default_name}_{ts}.pdf")
        fl = Gio.ListStore.new(Gtk.FileFilter)
        pdf_f = Gtk.FileFilter()
        pdf_f.set_name(_("PDF files"))
        pdf_f.add_pattern("*.pdf")
        fl.append(pdf_f)
        dialog.set_filters(fl)
        dialog.set_default_filter(pdf_f)
        dialog.save(self.window, None, callback, user_data)

    def _show_pdf_success(self, path: str) -> None:
        d = Adw.AlertDialog.new(
            _("Export Successful"),
            _("PDF report saved to") + f":\n{path}",
        )
        d.add_response("ok",   _("OK"))
        d.add_response("open", _("Open File"))
        d.set_response_appearance("open", Adw.ResponseAppearance.SUGGESTED)
        d.set_close_response("ok")

        def on_resp(dlg, resp):
            if resp == "open":
                try:
                    subprocess.run(["xdg-open", path], check=True)
                except Exception as exc:
                    self._show_error(_("Failed to open PDF") + f": {exc}")

        d.connect("response", on_resp)
        d.present(self.window)

    # Clipboard

    def _copy_to_clipboard(self, text: str) -> None:
        display = Gdk.Display.get_default()
        if display:
            display.get_clipboard().set(text)

    def _copy_step_by_index(self, idx: int) -> None:
        if not hasattr(self, "diagnostics") or idx >= len(self.diagnostics.steps):
            return
        step = self.diagnostics.steps[idx]
        if not step.details:
            return
        status_str = step.status.value.upper() if hasattr(step.status, "value") else str(step.status)
        txt = f"{step.name}: {status_str}\nDescription: {step.description}\nDetails: {step.details}"
        if getattr(step, "troubleshooting_tip", "") and step.status == DiagnosticStatus.FAILED:
            txt += f"\nTroubleshooting: {step.troubleshooting_tip}"
        self._copy_to_clipboard(txt)

    def _on_copy_all_diagnostics(self, _btn: Gtk.Button) -> None:
        if not hasattr(self, "diagnostics"):
            return
        lines = ["=== SIBERNET NETWORK DIAGNOSTICS ===", ""]
        for step in self.diagnostics.steps:
            status_str = step.status.value.upper() if hasattr(step.status, "value") else str(step.status)
            lines.append(f"{step.name}: {status_str}")
            if step.description:
                lines.append(f"  Description: {step.description}")
            if step.details:
                lines.append(f"  Details: {step.details}")
            lines.append("")
        self._copy_to_clipboard("\n".join(lines))

    # About / Welcome / Quit

    def on_about(self, _action=None, _param=None) -> None:
        about = Adw.AboutDialog(
            application_name="SIBERNET",
            application_icon="sibernet",
            developer_name="JackTekno",
            version="1.0.0",
            copyright="© 2026 SIBERIN",
            license_type=Gtk.License.GPL_2_0,
            comments=_(
                "SIBERIN Network Explorer\n\n"
                "A comprehensive GTK4 network analysis suite for Debian, Ubuntu, and deepin.\n"
                "Features real-time connection monitoring, suspicious traffic detection,\n"
                "network diagnostics, WiFi analysis, and 19+ built-in network tools.\n\n"
                "Originally derived from big-network-info by the BigLinux Team.\n"
                "SIBERNET is an independent hard fork — rebuilt for Debian/Ubuntu/deepin."
            ),
            website="https://github.com/SIBERIN/SIBERNET",
            issue_url="https://github.com/SIBERIN/SIBERNET/issues",
        )
        about.add_credit_section(
            "Developer",
            ["JackTekno — https://github.com/JackTekno"],
        )
        about.add_credit_section(
            "Organization",
            ["SIBERIN — https://github.com/SIBERIN"],
        )
        about.present(self.window)

    def on_welcome(self, _action=None, _param=None) -> None:
        WelcomeScreen.show_welcome(self.window, self.config_manager)

    def on_quit(self, _action=None, _param=None) -> None:
        if self.scanner:
            self.scanner.stop_scan()
        self.quit()

    # Window destroy

    def _on_window_destroy(self, _window) -> None:
        if hasattr(self, "wifi_view"):
            self.wifi_view.cleanup()
        if hasattr(self, "connection_tab"):
            self.connection_tab.cleanup()

    # Shared helpers

    def _show_error(self, message: str) -> None:
        d = Adw.AlertDialog(heading=_("Error"), body=message)
        d.add_response("ok", _("OK"))
        d.set_default_response("ok")
        d.set_close_response("ok")
        d.present(self.window)
