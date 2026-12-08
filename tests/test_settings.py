import json

from tekgrab.settings import Settings, SmartPreset


def test_roundtrip(tmp_path):
    s = Settings()
    s.proxy = "socks5://127.0.0.1:9050"
    s.last = SmartPreset(mode="audio", audio_format="opus", audio_bitrate=160)
    s.smart_mode = True
    path = s.save(tmp_path / "s.json")
    back = Settings.load(path)
    assert back == s


def test_default_location_is_config_dir(isolated_config):
    path = Settings().save()
    assert path.parent == isolated_config and path.name == "settings.json"


def test_corrupt_file_gives_defaults(tmp_path):
    p = tmp_path / "s.json"
    p.write_text("{not json")
    assert Settings.load(p) == Settings()


def test_wrong_types_and_unknown_keys_are_ignored(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"concurrency": "lots", "proxy": 5, "smart_mode": 1, "compat_h264": True,
                             "cookies_browser": "netscape-navigator", "bogus": 1,
                             "last": {"mode": "audio", "max_height": True, "audio_bitrate": 320}}))
    s = Settings.load(p)
    assert s.concurrency == 2 and s.proxy == "" and s.smart_mode is False and s.compat_h264 is True
    assert s.cookies_browser == ""
    assert s.last.mode == "audio" and s.last.max_height == 1080 and s.last.audio_bitrate == 320


def test_concurrency_is_clamped(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"concurrency": 99}))
    assert Settings.load(p).concurrency == 8


def test_missing_file(tmp_path):
    assert Settings.load(tmp_path / "nope.json") == Settings()
