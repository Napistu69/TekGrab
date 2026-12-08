"""Format lists shaped like yt-dlp's output for a YouTube video (no network)."""


def yt_formats():
    return [
        {"format_id": "18", "ext": "mp4", "vcodec": "avc1.42001E", "acodec": "mp4a.40.2", "height": 360, "fps": 30, "tbr": 500},
        {"format_id": "137", "ext": "mp4", "vcodec": "avc1.640028", "acodec": "none", "height": 1080, "fps": 30, "vbr": 4000},
        {"format_id": "248", "ext": "webm", "vcodec": "vp9", "acodec": "none", "height": 1080, "fps": 30, "vbr": 2500},
        {"format_id": "136", "ext": "mp4", "vcodec": "avc1.4d401f", "acodec": "none", "height": 720, "fps": 30, "vbr": 2000},
        {"format_id": "313", "ext": "webm", "vcodec": "vp9", "acodec": "none", "height": 2160, "fps": 30, "vbr": 16000},
        {"format_id": "401", "ext": "mp4", "vcodec": "av01.0.12M.08", "acodec": "none", "height": 2160, "fps": 30, "vbr": 12000},
        {"format_id": "139", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.5", "abr": 48},
        {"format_id": "140", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2", "abr": 129},
        {"format_id": "251", "ext": "webm", "vcodec": "none", "acodec": "opus", "abr": 135},
    ]


def h264_only_formats():
    return [
        {"format_id": "hls-720", "ext": "mp4", "vcodec": "avc1.64001f", "acodec": "mp4a.40.2", "height": 720, "tbr": 2500},
        {"format_id": "hls-360", "ext": "mp4", "vcodec": "avc1.64001e", "acodec": "mp4a.40.2", "height": 360, "tbr": 800},
    ]
