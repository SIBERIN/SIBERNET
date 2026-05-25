
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Gtk, Adw, GdkPixbuf, Pango
from pathlib import Path
from .translation import _
from ..core.config import ConfigManager

def _load_sibernet_icon(size: int = 80) -> Gtk.Widget:
    _root = Path(__file__).parent.parent.parent.parent
    search_paths = [
        # SVG (preferred — scalable)
        _root / "usr/share/icons/hicolor/scalable/apps/sibernet.svg",
Path("/usr/share/icons/hicolor/scalable/apps/sibernet.svg"),
        Path("/usr/local/share/icons/hicolor/scalable/apps/sibernet.svg"),
        # PNG fallbacks
        _root / "usr/share/icons/hicolor/256x256/apps/sibernet.png",
        Path("/usr/share/icons/hicolor/256x256/apps/sibernet.png"),
        Path("/usr/share/icons/hicolor/128x128/apps/sibernet.png"),
    ]
    for p in search_paths:
        if p.exists():
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    str(p), size, size, True
                )
                img = Gtk.Image.new_from_pixbuf(pixbuf)
                img.set_pixel_size(size)
                return img
            except Exception:
                pass

    # Fallback: named icon from theme
    img = Gtk.Image.new_from_icon_name("sibernet")
    img.set_pixel_size(size)
    img.add_css_class("accent")
    return img

class WelcomeScreen(Adw.Window):

    def __init__(self, parent: Gtk.Window, config_manager: ConfigManager):
        super().__init__()
        self.set_transient_for(parent)
        self.set_modal(True)
        self.set_title("SIBERNET")
        self.set_default_size(860, 620)
        self.set_resizable(True)

        self.config_manager = config_manager
        self.parent_window = parent
        self._setup_ui()
        self._load_startup_preference()

    # UI Construction

    def _setup_ui(self) -> None:
        header_bar = Adw.HeaderBar()
        header_bar.set_show_end_title_buttons(True)
        header_bar.add_css_class("flat")

        # Branded title in header
        title_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title_box.set_halign(Gtk.Align.CENTER)
        hdr_icon = Gtk.Image.new_from_icon_name("sibernet")
        hdr_icon.set_pixel_size(20)
        title_box.append(hdr_icon)
        hdr_lbl = Gtk.Label(label="SIBERNET — SIBERIN Network Explorer")
        hdr_lbl.add_css_class("heading")
        title_box.append(hdr_lbl)
        header_bar.set_title_widget(title_box)

        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        main_box.append(header_bar)
        self.set_content(main_box)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)
        main_box.append(scrolled)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        scrolled.set_child(content)

        content.append(self._build_hero())
        content.append(self._build_features_grid())
        content.append(self._build_bottom())

    def _build_hero(self) -> Gtk.Widget:
        hero = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        hero.set_halign(Gtk.Align.CENTER)
        hero.set_margin_top(28)
        hero.set_margin_bottom(16)

        logo = _load_sibernet_icon(88)
        logo.set_halign(Gtk.Align.CENTER)
        hero.append(logo)

        name_lbl = Gtk.Label()
        name_lbl.set_markup("<span weight='bold' size='xx-large'>SIBERNET</span>")
        name_lbl.set_halign(Gtk.Align.CENTER)
        hero.append(name_lbl)

        tag_lbl = Gtk.Label(label="SIBERIN Network Explorer · © 2026 SIBERIN")
        tag_lbl.add_css_class("dim-label")
        tag_lbl.set_halign(Gtk.Align.CENTER)
        hero.append(tag_lbl)

        return hero

    def _build_features_grid(self) -> Gtk.Widget:
        features = [
            ("network-wireless-symbolic",       _("Network Diagnostics"),
             _("Test internet, DNS, gateway, and link status step by step")),
            ("network-workgroup-symbolic",       _("Device Discovery"),
             _("Find all live hosts, services, and MAC vendors on your LAN")),
            ("network-wireless-symbolic",       _("WiFi Analyzer"),
             _("Real-time channel map, signal strength, and security info")),
            ("view-refresh-symbolic",           _("Connection Monitor"),
             _("Live TCP/UDP socket list with suspicious-traffic highlighting")),
            ("system-run-symbolic",             _("Network Tools"),
             _("Ping, Traceroute, Port Scan, DNS Lookup, Bandwidth & more")),
            ("emblem-system-symbolic",          _("Routing & DNS"),
             _("Full routing table and DNS resolver configuration viewer")),
            ("document-save-symbolic",          _("Export Reports"),
             _("Save results to PDF, TXT, or CSV with one click")),
            ("preferences-system-symbolic",     _("Custom Services"),
             _("Define custom ports and protocols for targeted scanning")),
            ("security-high-symbolic",          _("Anomaly Detection"),
             _("Auto-flag suspicious connections on risky or unusual ports")),
        ]

        grid = Gtk.Grid()
        grid.set_column_homogeneous(True)
        grid.set_row_homogeneous(False)
        grid.set_column_spacing(12)
        grid.set_row_spacing(12)
        grid.set_margin_start(20)
        grid.set_margin_end(20)
        grid.set_margin_bottom(16)

        for i, (icon_name, title, desc) in enumerate(features):
            col = i % 3
            row = i // 3
            card = self._make_feature_card(icon_name, title, desc)
            grid.attach(card, col, row, 1, 1)

        return grid

    def _make_feature_card(self, icon_name: str, title: str, desc: str) -> Gtk.Widget:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("card")
        card.set_hexpand(True)
        card.set_margin_start(4)
        card.set_margin_end(4)
        card.set_margin_top(4)
        card.set_margin_bottom(4)

        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        inner.set_margin_start(14)
        inner.set_margin_end(14)
        inner.set_margin_top(14)
        inner.set_margin_bottom(14)

        icon = Gtk.Image.new_from_icon_name(icon_name)
        icon.set_pixel_size(32)
        icon.add_css_class("accent")
        icon.set_halign(Gtk.Align.CENTER)
        inner.append(icon)

        t = Gtk.Label()
        t.set_markup(f"<span weight='bold'>{title.replace('&', '&amp;')}</span>")
        t.set_halign(Gtk.Align.CENTER)
        t.set_wrap(True)
        t.set_justify(Gtk.Justification.CENTER)
        inner.append(t)

        d = Gtk.Label(label=desc)
        d.add_css_class("caption")
        d.add_css_class("dim-label")
        d.set_halign(Gtk.Align.CENTER)
        d.set_wrap(True)
        d.set_justify(Gtk.Justification.CENTER)
        d.set_max_width_chars(32)
        d.set_ellipsize(Pango.EllipsizeMode.END)
        d.set_lines(2)
        inner.append(d)

        card.append(inner)
        return card

    def _build_bottom(self) -> Gtk.Widget:
        bottom = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        bottom.set_halign(Gtk.Align.CENTER)
        bottom.set_margin_bottom(24)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        row.set_halign(Gtk.Align.CENTER)

        lbl = Gtk.Label(label=_("Show this welcome screen on startup"))
        row.append(lbl)

        self.startup_switch = Gtk.Switch()
        self.startup_switch.connect("notify::active", self._on_switch_toggled)
        row.append(self.startup_switch)

        bottom.append(row)

        btn = Gtk.Button(label=_("Let's Start"))
        btn.add_css_class("suggested-action")
        btn.set_halign(Gtk.Align.CENTER)
        btn.connect("clicked", self._on_get_started)
        bottom.append(btn)

        return bottom

    # Helpers

    def _load_startup_preference(self) -> None:
        show = self.config_manager.get_setting("show_welcome_on_startup", True)
        self.startup_switch.set_active(show)

    def _on_switch_toggled(self, switch: Gtk.Switch, *_) -> None:
        self.config_manager.set_setting("show_welcome_on_startup", switch.get_active())
        self.config_manager.save_config()

    def _on_get_started(self, _btn: Gtk.Button) -> None:
        if hasattr(self.parent_window, "activate_tab"):
            self.parent_window.activate_tab("diagnostics")
        self.close()

    # Static helpers (used by main_window)

    @staticmethod
    def should_show_on_startup(config_manager: ConfigManager) -> bool:
        return config_manager.get_setting("show_welcome_on_startup", True)

    @staticmethod
    def show_welcome(parent: Gtk.Window, config_manager: ConfigManager) -> None:
        WelcomeScreen(parent, config_manager).present()

# Keep old method names for compatibility
WelcomeScreen.setup_ui = WelcomeScreen._setup_ui
