"""Packaging and licensing checks: no GPL mutagen in the build, license texts bundled, ffmpeg pinned."""
import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tekgrab import fetchers

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "packaging" / "tekgrab.spec"
WORKFLOW = ROOT / ".github" / "workflows" / "build-windows.yml"


def _spec_list(keyword: str) -> list[str]:
    """Collect string literals passed as keyword=<list> anywhere in the spec file."""
    tree = ast.parse(SPEC.read_text(encoding="utf-8"))
    out: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg == keyword and isinstance(node.value, (ast.List, ast.Tuple)):
            out += [e.value for e in node.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == keyword for t in node.targets):
            for sub in ast.walk(node.value):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    out.append(sub.value)
    return out


def test_spec_excludes_mutagen():
    assert "mutagen" in _spec_list("excludes")


def test_spec_bundles_licenses_folder():
    assert "licenses" in _spec_list("datas")


def test_ci_copies_licenses_and_checks_no_mutagen():
    wf = WORKFLOW.read_text(encoding="utf-8")
    assert "Copy-Item -Recurse licenses dist\\TekGrab\\licenses" in wf
    assert "mutagen (GPL) must not be bundled" in wf


def test_license_texts_present():
    lic = ROOT / "licenses"
    for name in ("yt-dlp-Unlicense.txt", "FFmpeg-LGPL-3.0.txt", "LGPL-3.0.txt", "GPL-3.0.txt",
                 "Deno-MIT.txt", "CPython-PSF.txt"):
        assert (lic / name).is_file() and (lic / name).stat().st_size > 500, name
    assert "Version 3, 29 June 2007" in (lic / "LGPL-3.0.txt").read_text(encoding="utf-8")
    assert "GNU GENERAL PUBLIC LICENSE" in (lic / "GPL-3.0.txt").read_text(encoding="utf-8")
    assert "MIT License" in (lic / "Deno-MIT.txt").read_text(encoding="utf-8")
    assert "PYTHON SOFTWARE FOUNDATION LICENSE" in (lic / "CPython-PSF.txt").read_text(encoding="utf-8")
    assert "public domain" in (lic / "yt-dlp-Unlicense.txt").read_text(encoding="utf-8")


def test_notices_are_correct():
    text = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    assert "LGPL v2.1" not in text
    assert "GNU LGPL v3-or-later" in text
    assert "mutagen" in text and "GPL v2-or-later" in text
    assert fetchers.BTBN_RELEASE in text
    for name in ("yt-dlp-Unlicense.txt", "FFmpeg-LGPL-3.0.txt", "LGPL-3.0.txt", "GPL-3.0.txt",
                 "Deno-MIT.txt", "CPython-PSF.txt"):
        assert f"licenses/{name}" in text, name


def test_ffmpeg_download_is_pinned_to_dated_release():
    assert fetchers.BTBN_RELEASE.startswith("autobuild-")
    assert "/latest" not in fetchers.BTBN
    assert fetchers.ffmpeg_asset("lgpl") == "ffmpeg-n9.1-12-g79619c55e3-win64-lgpl-shared-9.1.zip"
    assert fetchers.ffmpeg_asset("gpl") == "ffmpeg-n9.1-12-g79619c55e3-win64-gpl-shared-9.1.zip"
    assert fetchers.FFMPEG_SHA256["lgpl"] == "0a815b30835695c08bdcc280ae288378d636f3d42f1421521ce74df3ce9e0a4c"
    assert fetchers.FFMPEG_SHA256["gpl"] == "e4ef450ba028007f3d688ebe7af327ba60d2e9904519a33654e811f3e00fc27a"


def test_pinned_hash_is_enforced_without_reading_checksums_file(tmp_path, monkeypatch):
    calls = []

    def fake_get(url, progress=None):
        calls.append(url)
        return b"not the pinned build"
    monkeypatch.setattr(fetchers, "_get", fake_get)
    with pytest.raises(fetchers.FetchError, match="SHA-256"):
        fetchers.fetch_ffmpeg(tmp_path / "ff", "lgpl")
    assert not any(u.endswith("checksums.sha256") for u in calls)
    assert all(fetchers.BTBN_RELEASE in u for u in calls)


BLOCK_MUTAGEN = r'''
import sys

class _Block:
    def find_spec(self, name, path=None, target=None):
        if name == "mutagen" or name.startswith("mutagen."):
            raise ImportError("mutagen blocked for this test")
        return None

sys.meta_path.insert(0, _Block())
for m in [m for m in sys.modules if m == "mutagen" or m.startswith("mutagen.")]:
    del sys.modules[m]
try:
    import mutagen
except ImportError:
    pass
else:
    raise SystemExit("blocker did not work")

from pathlib import Path
from tekgrab import engine, ytdlp_loader
from tekgrab.settings import Settings

assert ytdlp_loader.yt_dlp.dependencies.mutagen is None, "yt-dlp still sees mutagen"
'''


def _run_blocked(code: str, extra_env: dict | None = None) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1")
    env.update(extra_env or {})
    return subprocess.run([sys.executable, "-c", BLOCK_MUTAGEN + code], capture_output=True, text=True, env=env)


def test_ytdlp_imports_with_mutagen_blocked():
    r = _run_blocked("print('ok', ytdlp_loader.version())\n")
    assert r.returncode == 0, r.stderr
    assert r.stdout.startswith("ok ")


@pytest.mark.skipif(not (os.environ.get("TEKGRAB_TEST_FFMPEG") or __import__("shutil").which("ffmpeg")),
                    reason="ffmpeg not available")
def test_engine_probe_and_download_with_mutagen_blocked(tmp_path):
    # Start our own local server with a generated clip (same recipe as test_engine_local).
    import functools
    import http.server
    import shutil
    import threading

    ff = os.environ.get("TEKGRAB_TEST_FFMPEG") or shutil.which("ffmpeg")
    root = tmp_path / "www"
    root.mkdir()
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                    "testsrc=size=320x240:rate=25:duration=2", "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                    "-c:v", "mpeg4", "-c:a", "aac", "-shortest", str(root / "clip.mp4")], check=True)
    httpd = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}/clip.mp4"
    code = f'''
s = Settings()
s.output_dir = {str(tmp_path / "out")!r}
s.ffmpeg_variant = "custom"
s.ffmpeg_custom_path = {ff!r}
s.js_runtime = "none"
r = engine.probe({url!r}, s)
assert r.kind == "video", r.kind
out = engine.download({url!r}, engine.OutputSpec("video", "mp4"), s)
assert Path(out).is_file() and Path(out).stat().st_size > 0
assert not any(m == "mutagen" or m.startswith("mutagen.") for m in sys.modules)
print("downloaded")
'''
    try:
        r = _run_blocked(code)
    finally:
        httpd.shutdown()
    assert r.returncode == 0, r.stderr
    assert "downloaded" in r.stdout


def test_pc_build_script_mirrors_ci():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    ps1 = (root / "packaging" / "build_windows.ps1").read_text(encoding="utf-8")
    ci = (root / ".github" / "workflows" / "build-windows.yml").read_text(encoding="utf-8")
    for needle in ("scripts\\fetch_deps.py", "packaging\\tekgrab.spec", "--smoke-gui", "mutagen", "LGPL-3.0.txt",
                   "deno.exe", "make_release.ps1"):
        assert needle in ps1, needle
    for needle in ("scripts/fetch_deps.py", "packaging/tekgrab.spec", "--smoke-gui", "deno.exe", "packaging/make_release.ps1"):
        assert needle in ci, needle
    # the installer, portable zip and SHA256SUMS.txt are made by one shared script for both the PC build and CI
    make = (root / "packaging" / "make_release.ps1").read_text(encoding="utf-8")
    for needle in ("Compress-Archive", "Get-FileHash", "SHA256SUMS.txt", "tekgrab.iss"):
        assert needle in make, needle
    assert '"3.12"' in ci and "py -3.12" in ps1                              # same Python as CI
    launch = (root / "packaging" / "launch.py").read_text(encoding="utf-8")
    assert "from tekgrab.__main__ import main" in launch                     # exe -> __main__ -> gui.app -> glass window
    app = (root / "src" / "tekgrab" / "gui" / "app.py").read_text(encoding="utf-8")
    assert "TekGrabWindow" in app and "main_window" not in app
