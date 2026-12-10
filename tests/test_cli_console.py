"""The command line must survive titles the Windows console code page cannot show."""
import io
from pathlib import Path

from tekgrab import __main__ as entry
from tekgrab import engine


def test_cli_prints_saved_path_with_unprintable_characters(monkeypatch, tmp_path, capsys):
    out = Path(tmp_path) / "Caminandes 3\uff1a Llamigos [x].mp4"          # full-width colon, not in cp1252
    monkeypatch.setattr(engine, "download", lambda url, spec, s, prog: out)
    legacy = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
    monkeypatch.setattr("sys.stdout", legacy)
    assert entry.cli(["https://example.org/v", "--out", str(tmp_path)]) == 0
    legacy.flush()
    assert b"Saved:" in legacy.buffer.getvalue() and b"Llamigos" in legacy.buffer.getvalue()
