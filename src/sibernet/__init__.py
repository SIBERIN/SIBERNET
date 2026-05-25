import os
import sys

# Prefer OpenGL renderer; Vulkan can cause issues on some Debian setups
if "GSK_RENDERER" not in os.environ:
    os.environ["GSK_RENDERER"] = "gl"

if __package__ is None:
    import pathlib
    _parent = pathlib.Path(__file__).parent.parent
    if str(_parent) not in sys.path:
        sys.path.insert(0, str(_parent))
    __package__ = "sibernet"

__version__ = "1.0.0"
__app_id__ = "id.siberin.sibernet"
__author__ = "JackTekno / SIBERIN"
__homepage__ = "https://github.com/SIBERIN/SIBERNET"
__upstream__ = "big-network-info by BigLinux Team"

def main() -> int:
    try:
        from .gui.main_window import NetworkScannerApp
        app = NetworkScannerApp()
        return app.run(sys.argv)
    except KeyboardInterrupt:
        print("\nSIBERNET interrupted by user.")
        return 0
    except Exception as exc:
        print(f"Fatal error: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
