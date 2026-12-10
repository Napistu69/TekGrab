import hashlib
import io
import zipfile

import pytest

from tekgrab import fetchers, updater


def _wheel(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_install_wheel_verifies_checksum(tmp_path):
    blob = _wheel({"yt_dlp/__init__.py": "x=1"})
    with pytest.raises(updater.UpdateError, match="Checksum"):
        updater.install_wheel(blob, "0" * 64, tmp_path)
    updater.install_wheel(blob, hashlib.sha256(blob).hexdigest(), tmp_path)
    assert (tmp_path / "yt_dlp" / "__init__.py").read_text() == "x=1"


def test_install_wheel_rejects_path_traversal(tmp_path):
    blob = _wheel({"../evil.py": "x"})
    with pytest.raises(updater.UpdateError, match="Unsafe"):
        updater.install_wheel(blob, hashlib.sha256(blob).hexdigest(), tmp_path)


def test_version_compare():
    assert updater._norm("2026.12.06") == (2026, 12, 6)
    assert updater._norm("2026.12.6") <= updater._norm("2026.12.06")
    assert updater._norm("2027.01.02") > updater._norm("2026.12.06")


def test_update_is_noop_when_current(monkeypatch):
    monkeypatch.setattr(updater, "latest_wheel", lambda pkg: ("2026.12.06", "u", "s"))
    assert "up to date" in updater.update_ytdlp("2026.12.06")


def test_ffmpeg_asset_names():
    assert fetchers.ffmpeg_asset("lgpl") == "ffmpeg-n9.1-12-g79619c55e3-win64-lgpl-shared-9.1.zip"
    assert fetchers.ffmpeg_asset("gpl") == "ffmpeg-n9.1-12-g79619c55e3-win64-gpl-shared-9.1.zip"
    assert fetchers.ffmpeg_asset("lgpl", shared=False) == "ffmpeg-n9.1-12-g79619c55e3-win64-lgpl-9.1.zip"
    with pytest.raises(ValueError):
        fetchers.ffmpeg_asset("nonfree")


def test_parse_checksums_and_verify():
    text = "abc  x\n" + "a" * 64 + "  ffmpeg.zip\n" + "B" * 64 + " *other.zip\n"
    sums = fetchers.parse_checksums(text)
    assert sums == {"ffmpeg.zip": "a" * 64, "other.zip": "b" * 64}
    data = b"hello"
    fetchers.verify(data, hashlib.sha256(data).hexdigest().upper())
    with pytest.raises(fetchers.FetchError):
        fetchers.verify(data, "0" * 64)


def test_fetch_ffmpeg_extracts_bin_and_license(tmp_path, monkeypatch):
    name = fetchers.ffmpeg_asset("lgpl")
    blob = _wheel({f"{name[:-4]}/bin/ffmpeg.exe": "MZ", f"{name[:-4]}/bin/ffprobe.exe": "MZ",
                   f"{name[:-4]}/bin/avcodec-62.dll": "MZ", f"{name[:-4]}/LICENSE.txt": "LGPL",
                   f"{name[:-4]}/doc/x.html": "doc"})
    sha = hashlib.sha256(blob).hexdigest()

    def fake_get(url, progress=None):
        return f"{sha}  {name}\n".encode() if url.endswith("checksums.sha256") else blob
    monkeypatch.setattr(fetchers, "_get", fake_get)
    dest = fetchers.fetch_ffmpeg(tmp_path / "ff", "lgpl", expected_sha256=sha)
    assert sorted(p.name for p in (dest / "bin").iterdir()) == ["avcodec-62.dll", "ffmpeg.exe", "ffprobe.exe"]
    assert (dest / "LICENSE.txt").read_text() == "LGPL" and sha in (dest / "SOURCE.txt").read_text()


def test_fetch_ffmpeg_rejects_bad_checksum(tmp_path, monkeypatch):
    monkeypatch.setattr(fetchers, "_get", lambda url, progress=None: b"junk")
    with pytest.raises(fetchers.FetchError):
        fetchers.fetch_ffmpeg(tmp_path / "ff", "lgpl", expected_sha256="0" * 64)


def test_deno_is_pinned_to_one_release_with_checksum(tmp_path, monkeypatch):
    from tekgrab import fetchers
    assert "/latest/" not in fetchers.DENO_URL and fetchers.DENO_VERSION in fetchers.DENO_URL
    assert len(fetchers.DENO_SHA256) == 64
    urls = []
    monkeypatch.setattr(fetchers, "_get", lambda url, progress=None: urls.append(url) or b"not the real deno")
    import pytest
    with pytest.raises(fetchers.FetchError):
        fetchers.fetch_deno(tmp_path / "deno")
    assert urls == [fetchers.DENO_URL]                      # no checksum file fetched: the pin is in the code
    assert not (tmp_path / "deno").exists()                  # nothing written on mismatch
