import pytest
from fixtures import h264_only_formats, yt_formats

from tekgrab import formats as fm


@pytest.mark.parametrize("raw,norm", [("avc1.640028", "h264"), ("h264", "h264"), ("vp09.00.40.08", "vp9"), ("vp9", "vp9"),
                                      ("av01.0.12M.08", "av1"), ("hvc1.1.6.L93", "hevc"), ("none", None), (None, None)])
def test_normalize_vcodec(raw, norm):
    assert fm.normalize_vcodec(raw) == norm


@pytest.mark.parametrize("raw,norm", [("mp4a.40.2", "aac"), ("opus", "opus"), ("vorbis", "vorbis"), ("mp3", "mp3"),
                                      ("ec-3", "eac3"), ("none", None)])
def test_normalize_acodec(raw, norm):
    assert fm.normalize_acodec(raw) == norm


def test_mp4_1080_prefers_h264_and_aac_for_pure_remux():
    sel = fm.select_video(yt_formats(), "mp4", 1080)
    assert sel.format_spec.startswith("137+140/")
    assert (sel.vcodec, sel.acodec, sel.merge_container) == ("h264", "aac", "mp4")
    assert "no re-encode" in sel.notes[-1]


def test_mp4_4k_remuxes_av1_into_mp4():
    sel = fm.select_video(yt_formats(), "mp4", 2160)
    assert sel.video_id == "401" and sel.audio_id == "140"
    assert sel.merge_container == "mp4"


def test_mp4_4k_compat_mode_needs_reencode_so_merges_to_mkv_first():
    sel = fm.select_video(yt_formats(), "mp4", 2160, compat=True)
    assert sel.height == 2160
    assert sel.merge_container == "mkv"
    assert "Re-encode video" in sel.notes[-1]


def test_webm_picks_vp9_and_opus():
    sel = fm.select_video(yt_formats(), "webm", 1080)
    assert sel.format_spec.startswith("248+251/")
    assert sel.merge_container == "webm"


def test_webm_from_h264_only_site_requires_reencode():
    sel = fm.select_video(h264_only_formats(), "webm", 1080)
    assert sel.video_id == "hls-720" and sel.audio_id is None
    assert sel.merge_container == "mkv"
    assert "Re-encode video + audio for WEBM" == sel.notes[-1]


def test_mkv_best_takes_highest_and_never_encodes():
    sel = fm.select_video(yt_formats(), "mkv", 0)
    assert sel.height == 2160 and sel.video_id == "401"
    assert sel.acodec == "opus"
    assert sel.merge_container == "mkv"


def test_max_height_below_everything_falls_back_to_lowest():
    sel = fm.select_video(h264_only_formats(), "mp4", 144)
    assert sel.video_id == "hls-360"


def test_generic_spec_when_no_formats():
    sel = fm.select_video([], "mp4", 720)
    assert sel.format_spec == "bv*[height<=720]+ba/b[height<=720]/wv*+ba/w"


def test_all_drm_formats_raise():
    with pytest.raises(fm.DrmError):
        fm.select_video([{"format_id": "x", "vcodec": "avc1", "height": 720, "has_drm": True}], "mp4", 720)


def test_drm_formats_are_skipped_when_clear_ones_exist():
    fmts = yt_formats() + [{"format_id": "drm", "vcodec": "avc1", "acodec": "none", "height": 4320, "has_drm": True}]
    assert fm.select_video(fmts, "mkv", 0).video_id != "drm"


@pytest.mark.parametrize("target,expected_id,copy", [
    ("m4a", "140", True), ("aac", "140", True), ("opus", "251", True), ("ogg", "251", True),
    ("mp3", "251", False), ("flac", "251", False), ("wav", "251", False)])
def test_audio_selection(target, expected_id, copy):
    sel = fm.select_audio(yt_formats(), target)
    assert sel.audio_id == expected_id
    assert fm.decide_audio(target, sel.acodec).copy is copy


@pytest.mark.parametrize("target,src,copy", [
    ("mp3", "mp3", True), ("mp3", "aac", False), ("m4a", "aac", True), ("m4a", "opus", False),
    ("aac", "aac", True), ("opus", "opus", True), ("opus", "vorbis", False), ("ogg", "vorbis", True),
    ("ogg", "opus", True), ("ogg", "aac", False), ("flac", "flac", True), ("flac", "aac", False),
    ("wav", "pcm", False), ("wav", "aac", False)])
def test_audio_decision_table(target, src, copy):
    d = fm.decide_audio(target, src)
    assert d.copy is copy
    assert d.ext == fm.AUDIO_EXT[target]


def test_force_encode_overrides_copy():
    assert fm.decide_audio("m4a", "aac", force_encode=True).copy is False


@pytest.mark.parametrize("container,v,a,compat,exp", [
    ("mp4", "h264", "aac", False, ("copy", "copy")),
    ("mp4", "vp9", "opus", False, ("copy", "copy")),
    ("mp4", "vp9", "opus", True, ("encode", "encode")),
    ("mp4", "h264", "vorbis", False, ("copy", "encode")),
    ("webm", "vp9", "opus", False, ("copy", "copy")),
    ("webm", "h264", "aac", False, ("encode", "encode")),
    ("webm", "av1", "aac", False, ("copy", "encode")),
    ("mkv", "h264", "aac", False, ("copy", "copy")),
    ("mkv", "mpeg2video", "pcm", False, ("copy", "copy")),
    ("mkv", "vp9", None, False, ("copy", "none")),
])
def test_video_decision_table(container, v, a, compat, exp):
    d = fm.decide_video(container, v, a, compat)
    assert (d.video, d.audio) == exp


def test_drm_message_detection():
    assert fm.is_drm_message("ERROR: [x] abc: This video is DRM protected")
    assert not fm.is_drm_message("HTTP Error 403")


def test_available_heights():
    assert fm.available_heights(yt_formats()) == [2160, 1080, 720, 360]


def test_audio_skips_codecless_hls_playlist_that_would_403():
    """Regression: a real YouTube run picked the codec-less HLS audio '233' and failed with HTTP 403."""
    fmts = yt_formats() + [{"format_id": "233", "acodec": None, "vcodec": None, "protocol": "m3u8_native",
                            "tbr": 9999, "format_note": "Default, low"}]
    for target in ("mp3", "m4a", "opus"):
        assert fm.select_audio(fmts, target).audio_id != "233"


def test_audio_prefers_plain_track_over_drc_variant():
    """YouTube also lists '-drc' (squashed dynamic range) copies of 251/140 at the same bitrate."""
    fmts = yt_formats() + [{"format_id": "251-drc", "acodec": "opus", "vcodec": "none", "abr": 999, "protocol": "https",
                            "format_note": "medium, DRC"},
                           {"format_id": "140-drc", "acodec": "mp4a.40.2", "vcodec": "none", "abr": 999, "protocol": "https",
                            "format_note": "medium, DRC"}]
    assert fm.select_audio(fmts, "mp3").audio_id == "251"
    assert fm.select_audio(fmts, "m4a").audio_id == "140"
