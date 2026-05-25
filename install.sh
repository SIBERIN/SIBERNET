#!/usr/bin/env bash
# SIBERNET installation script for Debian/Ubuntu/deepin
# Copyright © 2026 SIBERIN — https://github.com/SIBERIN/SIBERNET
# GNU GPL v2

set -euo pipefail

APP_NAME="sibernet"
SRC_PKG="src/sibernet"
INSTALL_PYTHON_DIR="/usr/lib/python3/dist-packages"
INSTALL_BIN="/usr/bin/sibernet"
INSTALL_DESKTOP="/usr/share/applications/id.siberin.sibernet.desktop"
INSTALL_ICON_DIR="/usr/share/icons/hicolor/scalable/apps"
ICON_SRC="usr/share/icons/hicolor/scalable/apps/sibernet.svg"

# ── Colour helpers ────────────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
info()    { echo -e "${GREEN}[INFO]${NC}  $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error()   { echo -e "${RED}[ERROR]${NC} $*" >&2; exit 1; }

# ── Root check ────────────────────────────────────────────────────────────────
[[ "$(id -u)" -eq 0 ]] || error "Run this script as root: sudo ./install.sh"

# ── Working directory ─────────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
[[ -d "$SRC_PKG" ]] || error "Source package '$SRC_PKG' not found. Run from the project root."

# ── System dependencies ───────────────────────────────────────────────────────
info "Installing system dependencies via apt…"
apt-get update -qq
apt-get install -y --no-install-recommends \
    python3 \
    python3-gi \
    python3-gi-cairo \
    gir1.2-gtk-4.0 \
    gir1.2-adw-1 \
    python3-netifaces \
    python3-requests \
    python3-reportlab \
    iproute2 \
    net-tools \
    avahi-daemon \
    avahi-utils \
    arp-scan \
    speedtest-cli \
    nmap \
    mtr-tiny \
    xdg-utils \
    || warn "Some optional packages may not be available."

# ── Python package ────────────────────────────────────────────────────────────
info "Installing $APP_NAME Python package…"
DEST="$INSTALL_PYTHON_DIR/$APP_NAME"
rm -rf "$DEST"
cp -r "$SRC_PKG" "$DEST"
chmod -R 755 "$DEST"

# ── Launcher script ───────────────────────────────────────────────────────────
info "Installing launcher at $INSTALL_BIN…"
cat > "$INSTALL_BIN" << 'LAUNCHER'
#!/usr/bin/env python3
import sys
import sibernet
sys.exit(sibernet.main())
LAUNCHER
chmod 755 "$INSTALL_BIN"

# ── Desktop file ──────────────────────────────────────────────────────────────
info "Installing desktop file…"
install -Dm644 "usr/share/applications/id.siberin.sibernet.desktop" \
    "$INSTALL_DESKTOP"

# ── Icon (SVG + PNG sizes) ────────────────────────────────────────────────────
if [[ -f "$ICON_SRC" ]]; then
    info "Installing scalable SVG icon…"
    install -Dm644 "$ICON_SRC" "$INSTALL_ICON_DIR/sibernet.svg"
    # Install pre-rendered PNG icons for every standard size
    for size in 16 22 32 48 64 128 256; do
        png_src="usr/share/icons/hicolor/${size}x${size}/apps/sibernet.png"
        png_dst="/usr/share/icons/hicolor/${size}x${size}/apps/sibernet.png"
        if [[ -f "$png_src" ]]; then
            install -Dm644 "$png_src" "$png_dst"
        fi
    done
    info "PNG icons installed."
else
    warn "Icon file '$ICON_SRC' not found — skipping icon install."
fi

# ── Post-install hooks ────────────────────────────────────────────────────────
info "Updating desktop and icon caches…"
update-desktop-database /usr/share/applications 2>/dev/null || true
gtk-update-icon-cache -f -t /usr/share/icons/hicolor 2>/dev/null || true
# KDE / Plasma icon cache
kbuildsycoca6 --noincremental 2>/dev/null || kbuildsycoca5 --noincremental 2>/dev/null || true
xdg-icon-resource forceupdate 2>/dev/null || true

# ── Done ──────────────────────────────────────────────────────────────────────
echo ""
info "SIBERNET installed successfully!"
info "Launch with: sibernet"
info "Or find it in your application menu."
