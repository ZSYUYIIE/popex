"""Why a link gave no sound, in words that help a musician, with what yt-dlp said behind them."""

from __future__ import annotations

import re

#: What yt-dlp may run the scripts of a site with. It only looks for Deno unless it is told of others.
JS_RUNTIMES = ("deno", "node")

_OR_A_FILE = "You can also add the recording as a file."
_NO_RUNTIME = "no supported javascript runtime"
# The first that fits counts, so what is particular comes before what is general.
_REASONS: tuple[tuple[str, str], ...] = (
    (
        r"not a bot|too many requests|http error 429",
        "The site wants proof that a person is asking, and PopEx cannot give it. It often helps to try again later.",
    ),
    (
        r"confirm your age|age.restricted|members.only|members on level|join this channel|private video|video is private"
        r"|registered users|login required|sign in|log in",
        "This recording can only be opened with an account, and PopEx never signs in.",
    ),
    (r"premieres in|live event will begin|will begin in", "This recording is not out yet."),
    (
        r"in your country|from your location|geo.restrict",
        "The site does not offer this recording in your country.",
    ),
    (
        r"video unavailable|video is (?:not available|unavailable|no longer available)|has been removed|been terminated",
        "The site says that this recording is not available. It may have been removed, or the link has a mistake.",
    ),
    (
        r"getaddrinfo|name resolution|name or service not known|nodename nor servname|network is unreachable"
        r"|timed out|connection (?:refused|reset|aborted)|failed to establish|unable to connect",
        "The site could not be reached. Check the internet connection and try again.",
    ),
)


class LinkLog:
    """Keeps what yt-dlp says instead of printing it: some reasons are only told, not raised."""

    def __init__(self) -> None:
        self.said: list[str] = []

    def debug(self, message: str) -> None:
        self.said.append(message)

    info = warning = error = debug

    def heard(self, pattern: str) -> bool:
        return any(re.search(pattern, line, re.IGNORECASE) for line in self.said)


def explain_link_error(raw: str, log: LinkLog, version: str) -> str:
    """One paragraph for the musician, and on the next line the words of yt-dlp."""
    plain = raw.replace("’", "'")
    for pattern, reason in _REASONS:
        if re.search(pattern, plain, re.IGNORECASE):
            break
    else:
        if log.heard(_NO_RUNTIME):
            reason = (
                "PopEx found neither Node.js 22 (or newer) nor Deno on this computer, and YouTube links need one of them. "
                "Install one, start PopEx again and try the link once more."
            )
        else:
            reason = (
                "The site may have changed since this version of yt-dlp, the program that PopEx reads links with. "
                "A newer one often helps: the README says how, under YouTube links."
            )
    return f"{reason} {_OR_A_FILE}\nyt-dlp {version}: {raw}"


def too_long(seconds: float, limit: int) -> str:
    return (
        f"This recording lasts {_length(seconds)}, and PopEx takes up to {_length(limit)}. "
        "Cut out the part that you need and add it as a file."
    )


def too_large(limit_mb: int) -> str:
    return f"The sound of this link is larger than {limit_mb} MB, the most that PopEx fetches. {_OR_A_FILE}"


LIVE = "This is a live stream, and PopEx needs a finished recording. Try again when it is over and can be played back."
NOTHING_FOUND = f"The link gave no sound. {_OR_A_FILE}"


def _length(seconds: float) -> str:
    minutes = max(1, round(seconds / 60))
    if minutes < 60:
        return f"{minutes} minute{'s' * (minutes != 1)}"
    hours, rest = divmod(minutes, 60)
    return f"{hours} hour{'s' * (hours != 1)}" + (f" {rest} minutes" if rest > 1 else " 1 minute" if rest else "")


__all__ = ["JS_RUNTIMES", "LIVE", "LinkLog", "NOTHING_FOUND", "explain_link_error", "too_large", "too_long"]
