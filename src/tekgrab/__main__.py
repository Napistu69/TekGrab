"""Entry point: GUI by default; `--cli URL [options]` for headless use."""
from __future__ import annotations

import argparse
import sys

from .branding import APP_NAME, APP_VERSION


def _safe_console() -> None:
    """Windows consoles often use a legacy code page (cp1252). A title with a character it cannot show
    (e.g. a full-width colon) must never crash the command line, so unprintable characters become '?'."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def cli(argv: list[str]) -> int:
    _safe_console()
    from . import engine
    from .formats import AUDIO_FORMATS, VIDEO_CONTAINERS, DrmError
    from .settings import Settings

    p = argparse.ArgumentParser(prog=APP_NAME.lower(), description=f"{APP_NAME} command line")
    p.add_argument("url")
    p.add_argument("--audio", choices=AUDIO_FORMATS, help="audio-only output format")
    p.add_argument("--bitrate", type=int, default=0, help="audio bitrate in kbps when re-encoding (0 = best)")
    p.add_argument("--container", choices=VIDEO_CONTAINERS, default="mp4")
    p.add_argument("--height", type=int, default=1080, help="max video height (0 = best)")
    p.add_argument("--subs", action="store_true")
    p.add_argument("--embed-subs", action="store_true")
    p.add_argument("--out", help="output folder (default: settings)")
    a = p.parse_args(argv)
    s = Settings.load()
    if a.out:
        s.output_dir = a.out
    spec = engine.OutputSpec("audio" if a.audio else "video", a.container, a.height, a.audio or "mp3", a.bitrate,
                             a.subs, a.embed_subs)

    def prog(pr):
        print(f"\r{pr.stage:<12} {pr.fraction * 100:5.1f}% {pr.text[:60]:<60}", end="", flush=True)
    try:
        path = engine.download(a.url, spec, s, prog)
    except DrmError as exc:
        print(f"\n{exc}")
        return 3
    except Exception as exc:  # noqa: BLE001
        print(f"\nError: {exc}")
        return 1
    print(f"\nSaved: {path}")
    return 0


def smoke_gui() -> int:
    """Build the real window offscreen with throwaway settings, then quit. Exit 0 = the GUI starts.
    Used by the build script and CI on the frozen exe; touches no network and no real settings."""
    import os
    import tempfile
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["TEKGRAB_CONFIG_DIR"] = tempfile.mkdtemp(prefix="tekgrab-smoke-")
    from PySide6.QtWidgets import QApplication
    app = QApplication([])
    from . import paths
    from .gui.theme.manager import install
    from .gui.window import TekGrabWindow
    install(paths.config_dir())
    from .gui.theme.wheel import install_wheel_router
    install_wheel_router()
    win = TekGrabWindow(startup_checks=False)
    win.show()
    for key in ("download", "queue", "history", "about"):
        win.navigate(key)
    win.open_settings()
    app.processEvents()
    ok = win.download_page.title.text() == "No link yet"
    win.close()
    print("GUI OK" if ok else "GUI FAILED")
    return 0 if ok else 1


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--smoke-gui":
        return smoke_gui()
    if len(sys.argv) > 1 and sys.argv[1] == "--cli":
        return cli(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "--version":
        print(f"{APP_NAME} {APP_VERSION}")
        return 0
    from .gui.app import main as gui_main
    return gui_main()


if __name__ == "__main__":
    sys.exit(main())
