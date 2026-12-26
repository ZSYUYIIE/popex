"""Recordings from links, through the real yt-dlp with a made-up site: nothing leaves this computer."""

from __future__ import annotations

import http.server
import threading
from dataclasses import replace

import pytest
import yt_dlp
from yt_dlp.extractor.common import InfoExtractor

from app import media
from app.config import Settings
from app.link_errors import JS_RUNTIMES, LinkLog, explain_link_error


class _Sound(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", str(3 * 1024 * 1024))
        self.end_headers()

    def log_message(self, *_args):
        pass


@pytest.fixture
def link_error(tmp_path, monkeypatch):
    """What PopEx says of a link when the site answers with ``info``, or refuses with ``says``."""
    seen = {}

    def ask(info=None, says=None, **settings):
        class Site(InfoExtractor):
            IE_NAME, _VALID_URL = "youtube", r"made-up:(?P<id>\w+)"

            def _real_extract(self, url):
                if says:
                    raise yt_dlp.utils.ExtractorError(says, expected=True)
                return {"id": "a", "title": "A song", "ext": "mp3", "vcodec": "none", "url": "http://127.0.0.1:9/a.mp3", **(info or {})}

        class Downloader(real):
            def __init__(self, options):
                seen.update(options)
                super().__init__({**options, "proxy": ""}, auto_init=False)
                self.add_info_extractor(Site())

        monkeypatch.setattr(yt_dlp, "YoutubeDL", Downloader)
        with pytest.raises(media.MediaProcessingError) as error:
            media.process_url(
                "a" * 32, "made-up:song", replace(Settings.from_env(), data_dir=tmp_path, **settings),
                lambda *_: None, lambda *_: None,
            )
        assert not list(tmp_path.rglob("source*"))
        return str(error.value)

    real = yt_dlp.YoutubeDL
    ask.options = seen
    return ask


def test_a_recording_that_is_too_long_says_so(link_error):
    assert link_error({"duration": 4000}, max_duration_seconds=1800).startswith(
        "This recording lasts 1 hour 7 minutes, and PopEx takes up to 30 minutes."
    )


def test_a_live_stream_says_so(link_error):
    assert link_error({"is_live": True}).startswith("This is a live stream")


def test_a_sound_that_is_too_large_says_so(link_error):
    server = http.server.HTTPServer(("127.0.0.1", 0), _Sound)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        said = link_error({"url": f"http://127.0.0.1:{server.server_port}/a.mp3"}, max_filesize_mb=2)
    finally:
        server.shutdown()
        server.server_close()
    assert "larger than 2 MB" in said


@pytest.mark.parametrize(("says", "reason"), [
    ("Sign in to confirm you’re not a bot. Use --cookies-from-browser", "wants proof that a person is asking"),
    ("Private video. Sign in if you've been granted access to this video", "only be opened with an account"),
    ("Sign in to confirm your age. This video may be inappropriate", "only be opened with an account"),
    ("Video unavailable. This video has been removed by the uploader", "is not available"),
    ("The uploader has not made this video available in your country", "in your country"),
    ("Premieres in 3 hours", "not out yet"),
    ("Unable to download API page: [Errno -2] Name or service not known", "could not be reached"),
    ("Requested format is not available. Use --list-formats", "A newer one often helps"),
])
def test_the_reason_comes_first_and_the_words_of_yt_dlp_after_it(link_error, says, reason):
    first, rest = link_error(says=says).split("\n")
    assert reason in first and "as a file" in first and "--" not in first
    assert rest.startswith(f"yt-dlp {yt_dlp.version.__version__}: ") and says[:20] in rest


def test_node_and_deno_are_both_used(link_error, capfd):
    # yt-dlp starts only the runtimes that it is told of, and Deno; a computer with Node.js had none.
    link_error(says="Requested format is not available")
    assert link_error.options["js_runtimes"] == {"deno": {}, "node": {}} == {name: {} for name in JS_RUNTIMES}
    with yt_dlp.YoutubeDL({"quiet": True, "js_runtimes": link_error.options["js_runtimes"]}) as downloader:
        assert set(downloader.params["js_runtimes"]) == {"deno", "node"}
    assert "ERROR" not in "".join(capfd.readouterr())


def test_details_leave_out_what_is_not_meant_for_popex(link_error):
    unexpected = "Unable to extract player; please report this issue on  https://github.com/x , filling out the template"
    assert link_error(says=unexpected).endswith("Unable to extract player")
    bot = "Sign in to confirm you’re not a bot. Use --cookies. See  https://github.com/x/wiki  for details"
    assert "https:" not in link_error(says=bot)


def test_a_missing_runtime_is_named():
    log = LinkLog()
    log.warning("No supported JavaScript runtime could be found. Only deno is enabled by default")
    assert "neither Node.js 22 (or newer) nor Deno" in explain_link_error("Requested format is not available", log, "1")
    assert "in your country" in explain_link_error("not available in your country", log, "1")
