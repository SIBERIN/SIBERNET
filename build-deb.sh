#!/usr/bin/env bash
# Build the SIBERNET .deb package
# Copyright © 2026 SIBERIN — https://github.com/SIBERIN/SIBERNET
# GNU GPL v2

set -euo pipefail

PKG_NAME="sibernet"
PKG_VERSION="1.0.0"
PKG_ARCH="all"
DEB_NAME="${PKG_NAME}_${PKG_VERSION}_${PKG_ARCH}.deb"
BUILD_DIR="$(mktemp -d)"

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
info()  { echo -e "${GREEN}[BUILD]${NC} $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*" >&2; rm -rf "$BUILD_DIR"; exit 1; }

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ── Check tools ───────────────────────────────────────────────────────────────
command -v dpkg-deb >/dev/null || error "dpkg-deb not found. Install dpkg-dev: apt install dpkg-dev"
command -v fakeroot >/dev/null || error "fakeroot not found. Install: apt install fakeroot"

info "Building $DEB_NAME…"
info "Staging directory: $BUILD_DIR"

# ── Staging tree ──────────────────────────────────────────────────────────────
PYTHON_DIR="$BUILD_DIR/usr/lib/python3/dist-packages/$PKG_NAME"
BIN_DIR="$BUILD_DIR/usr/bin"
APP_DIR="$BUILD_DIR/usr/share/applications"
ICON_DIR="$BUILD_DIR/usr/share/icons/hicolor/scalable/apps"
DOC_DIR="$BUILD_DIR/usr/share/doc/$PKG_NAME"

mkdir -p "$PYTHON_DIR" "$BIN_DIR" "$APP_DIR" "$ICON_DIR" "$DOC_DIR"

# ── Copy Python package ───────────────────────────────────────────────────────
[[ -d "src/sibernet" ]] || error "src/sibernet/ not found."
cp -r src/sibernet/. "$PYTHON_DIR/"
find "$PYTHON_DIR" -name "*.pyc" -delete
find "$PYTHON_DIR" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true

# ── Launcher ──────────────────────────────────────────────────────────────────
cat > "$BIN_DIR/sibernet" << 'LAUNCHER'
#!/usr/bin/env python3
import sys
import sibernet
sys.exit(sibernet.main())
LAUNCHER
chmod 755 "$BIN_DIR/sibernet"

# ── Desktop file ──────────────────────────────────────────────────────────────
DESKTOP_SRC="usr/share/applications/id.siberin.sibernet.desktop"
[[ -f "$DESKTOP_SRC" ]] || error "Desktop file not found: $DESKTOP_SRC"
install -Dm644 "$DESKTOP_SRC" "$APP_DIR/id.siberin.sibernet.desktop"

# ── Icons (SVG + all PNG sizes) ───────────────────────────────────────────────
ICON_SRC="usr/share/icons/hicolor/scalable/apps/sibernet.svg"
if [[ -f "$ICON_SRC" ]]; then
    install -Dm644 "$ICON_SRC" "$ICON_DIR/sibernet.svg"
    for size in 16 22 32 48 64 128 256; do
        png_src="usr/share/icons/hicolor/${size}x${size}/apps/sibernet.png"
        png_dst="$BUILD_DIR/usr/share/icons/hicolor/${size}x${size}/apps/sibernet.png"
        [[ -f "$png_src" ]] && install -Dm644 "$png_src" "$png_dst"
    done
    info "Icons installed (SVG + 7 PNG sizes)."
else
    warn "Icon '$ICON_SRC' not found — package will ship without icon."
fi

# ── License & docs ────────────────────────────────────────────────────────────
[[ -f "LICENSE" ]] && install -Dm644 LICENSE "$DOC_DIR/copyright"
[[ -f "README.md" ]] && install -Dm644 README.md "$DOC_DIR/README.md"
[[ -f "README-id.md" ]] && install -Dm644 README-id.md "$DOC_DIR/README-id.md"

# ── DEBIAN control ────────────────────────────────────────────────────────────
mkdir -p "$BUILD_DIR/DEBIAN"
cp DEBIAN/control   "$BUILD_DIR/DEBIAN/control"
cp DEBIAN/postinst  "$BUILD_DIR/DEBIAN/postinst"
cp DEBIAN/postrm    "$BUILD_DIR/DEBIAN/postrm"
chmod 755 "$BUILD_DIR/DEBIAN/postinst" "$BUILD_DIR/DEBIAN/postrm"

# Update Installed-Size
INSTALLED_KB=$(du -sk "$BUILD_DIR" | awk '{print $1}')
sed -i "s/^Installed-Size:.*/Installed-Size: $INSTALLED_KB/" "$BUILD_DIR/DEBIAN/control"

# ── Build .deb ────────────────────────────────────────────────────────────────
fakeroot dpkg-deb --build "$BUILD_DIR" "$SCRIPT_DIR/$DEB_NAME"
rm -rf "$BUILD_DIR"

info "Package built: $SCRIPT_DIR/$DEB_NAME"
info "Install with:  sudo apt install ./$DEB_NAME"
