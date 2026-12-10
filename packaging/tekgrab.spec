# PyInstaller spec: one-folder build with a windowed GUI exe and a console CLI exe.
# Run from the repo root:  pyinstaller packaging/tekgrab.spec --noconfirm
# Optional bundled extras (fetched by scripts/fetch_deps.py):  vendor/ffmpeg/, vendor/deno/
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT / "src"))
from tekgrab.branding import APP_NAME  # noqa: E402

datas = [(str(ROOT / "LICENSE"), "."), (str(ROOT / "THIRD_PARTY_NOTICES.md"), "."),
         (str(ROOT / "licenses"), "licenses")]  # third-party license texts
for extra in ("ffmpeg", "deno"):
    d = ROOT / "vendor" / extra
    if d.is_dir():
        datas.append((str(d), extra))
datas += collect_data_files("yt_dlp_ejs")
if (ROOT / "packaging" / "icon.ico").is_file():
    datas.append((str(ROOT / "packaging" / "icon.ico"), "icon"))   # window / taskbar / title bar logo

hiddenimports = collect_submodules("yt_dlp") + collect_submodules("yt_dlp_ejs") + collect_submodules("tekgrab")

COMMON = dict(
    pathex=[str(ROOT / "src")],
    datas=datas,
    hiddenimports=hiddenimports,
    # mutagen (GPL-2.0-or-later) is an optional yt-dlp extra used only for embedding thumbnails,
    # which TekGrab does not do. It is left out so the MIT build ships no GPL library.
    excludes=["tkinter", "mutagen", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore",
              "PySide6.QtQuick3D", "PySide6.QtMultimedia", "PySide6.QtPdf"],
)
ICON = str(ROOT / "packaging" / "icon.ico")  # exe icon for both exes (PyInstaller fails loudly if it is missing)

a_gui = Analysis([str(ROOT / "packaging" / "launch.py")], **COMMON)
a_cli = Analysis([str(ROOT / "packaging" / "launch_cli.py")], **COMMON)

gui = EXE(PYZ(a_gui.pure), a_gui.scripts, [], exclude_binaries=True, name=APP_NAME, console=False, icon=ICON)
cli = EXE(PYZ(a_cli.pure), a_cli.scripts, [], exclude_binaries=True, name=f"{APP_NAME.lower()}-cli", console=True, icon=ICON)

coll = COLLECT(gui, cli, a_gui.binaries, a_gui.datas, a_cli.binaries, a_cli.datas,
               name=APP_NAME, strip=False, upx=False)
