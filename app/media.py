from __future__ import annotations

import filecmp
import json
import logging
import re
import shutil
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping
from uuid import uuid4

import numpy as np
import soundfile as sf

from app.config import Settings
from app.disk_room import copy_and_draft_mb, shortage
from app.file_tags import recording_name, tags_of
from app.link_errors import JS_RUNTIMES, LIVE, NOTHING_FOUND, LinkLog, explain_link_error, too_large, too_long


class MediaProcessingError(RuntimeError):
    """Raised when an imported source cannot be prepared for analysis."""


@dataclass(frozen=True)
class MediaResult:
    title: str
    uploader: str | None
    duration_seconds: float | None
    source_format: str | None
    sample_rate: int | None
    channel_count: int | None
    source_file_name: str
    normalized_file_name: str
    files: tuple[str, ...]


ProgressCallback = Callable[[float], None]
StageCallback = Callable[[str, str, float], None]
_LOGGER = logging.getLogger(__name__)
# What FFmpeg says of a file that is damaged, cut off, or no recording at all.
_UNREADABLE = re.compile(
    r"Invalid data found|Failed to read frame size|moov atom not found|"
    r"could not find codec parameters|does not contain any stream",
    re.IGNORECASE,
)
UNREADABLE_FILE = (
    "This file could not be read as a recording. It may be damaged or only partly copied; "
    "try another copy of it, or save it again as MP3 or WAV."
)
_processing_lock = threading.Lock()
_BLOCK_FRAMES = 1 << 18
#: An offset of a tenth of what sounds adds half a percent to its level; from half of the smallest step there is one.
_OFFSET_SHARE, _LEAST_OFFSET = 0.1, 0.5
# Low sounds reach both sides of a recording alike, and producers keep bass and
# kick in the middle. With a side upside down they cancel most of all, while a
# synthesizer made to cancel by itself leaves them alone.
_REGISTERS_HZ = (40.0, 120.0, 300.0, 800.0, 2000.0, 5000.0, 20000.0)
_LOW_REGISTERS, _LOW_RATIO, _OTHER_RATIO = 2, 2.0, 0.5
_HEARD_SHARE = 0.003


def process_url(
    job_id: str,
    source_url: str,
    settings: Settings,
    stage_callback: StageCallback,
    progress_callback: ProgressCallback,
) -> MediaResult:
    job_dir = secure_job_dir(settings, job_id, create=True)
    stage_callback("extracting_audio", "Fetching the sound from the link.", 8)

    try:
        import yt_dlp
    except ImportError as exc:
        cleanup_job_dir(job_dir)
        raise MediaProcessingError("yt-dlp is not installed.") from exc

    full = shortage(job_dir, 0)
    if full:
        cleanup_job_dir(job_dir)
        raise MediaProcessingError(full)

    log, refused = LinkLog(), []

    def match_filter(info: Mapping[str, Any], *, incomplete: bool = False) -> str | None:
        # yt-dlp skips what is refused here without an error, so the reason is kept.
        if incomplete:
            return None
        reason, duration = None, info.get("duration")
        if info.get("is_live"):
            reason = LIVE
        elif duration and float(duration) > settings.max_duration_seconds:
            reason = too_long(float(duration), settings.max_duration_seconds)
        if reason:
            refused.append(reason)
        return reason

    def progress_hook(data: Mapping[str, Any]) -> None:
        if data.get("status") == "downloading":
            total = data.get("total_bytes") or data.get("total_bytes_estimate")
            downloaded = data.get("downloaded_bytes") or 0
            if total:
                progress_callback(min(62.0, max(10.0, downloaded / total * 52 + 10)))
        elif data.get("status") == "finished":
            progress_callback(65.0)

    options: dict[str, Any] = {
        "format": "bestaudio/best",
        "outtmpl": str(job_dir / "source.%(ext)s"),
        "noplaylist": True,
        "overwrites": False,
        "max_filesize": settings.max_filesize_bytes,
        "match_filter": match_filter,
        "progress_hooks": [progress_hook],
        "quiet": True,
        "noprogress": True,
        "logger": log,
        "js_runtimes": {name: {} for name in JS_RUNTIMES},
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": settings.audio_quality,
            }
        ],
    }

    try:
        with _processing_lock:
            with yt_dlp.YoutubeDL(options) as downloader:
                info = downloader.extract_info(source_url, download=True)
    except Exception as exc:
        cleanup_job_dir(job_dir)
        # yt-dlp ends with where to report it and how to update a copy of its own: neither is meant for PopEx.
        said = re.split(r"; please report this issue on", str(exc))[0].removeprefix("ERROR: ")
        raw = friendly_error(re.sub(r"\s*(?:See\s+)?https?://\S+", "", said), settings=settings)
        raise MediaProcessingError(explain_link_error(raw, log, yt_dlp.version.__version__)) from exc
    if refused:
        cleanup_job_dir(job_dir)
        raise MediaProcessingError(refused[0])

    source_path = job_dir / "source.mp3"
    if not source_path.is_file():
        candidates = sorted(
            path
            for path in job_dir.iterdir()
            if path.is_file() and path.name != "analysis.wav"
        )
        if not candidates:
            cleanup_job_dir(job_dir)
            large = log.heard("larger than max-filesize")
            raise MediaProcessingError(too_large(settings.max_filesize_mb) if large else NOTHING_FOUND)
        source_path = candidates[0]

    title = str(info.get("title") or "Imported URL audio")
    uploader = info.get("uploader") or info.get("channel")
    return prepare_source(
        job_id=job_id,
        source_path=source_path,
        title=title,
        uploader=str(uploader) if uploader else None,
        settings=settings,
        stage_callback=stage_callback,
        progress_callback=progress_callback,
        metadata_extra={
            "source_type": "url",
            "source_url": source_url,
            "extractor": info.get("extractor_key") or info.get("extractor"),
            "source_id": info.get("id"),
            "webpage_url": info.get("webpage_url") or source_url,
        },
    )


def process_upload(
    job_id: str,
    source_file_name: str,
    original_filename: str,
    settings: Settings,
    stage_callback: StageCallback,
    progress_callback: ProgressCallback,
) -> MediaResult:
    job_dir = secure_job_dir(settings, job_id)
    source_path = resolve_job_file(job_dir, source_file_name)
    if not source_path.is_file():
        raise MediaProcessingError("The uploaded source file is missing.")
    return prepare_source(
        job_id=job_id,
        source_path=source_path,
        title=None,
        uploader=None,
        settings=settings,
        stage_callback=stage_callback,
        progress_callback=progress_callback,
        metadata_extra={
            "source_type": "upload",
            "original_filename": original_filename,
        },
    )


def prepare_source(
    *,
    job_id: str,
    source_path: Path,
    title: str | None,
    uploader: str | None,
    settings: Settings,
    stage_callback: StageCallback,
    progress_callback: ProgressCallback,
    metadata_extra: Mapping[str, Any],
) -> MediaResult:
    """Check the source and make the copy to listen to. Without a ``title`` the file says what it is called."""
    job_dir = secure_job_dir(settings, job_id)
    source_path = resolve_job_file(job_dir, source_path.name)

    stage_callback("validating", "Checking the file.", 68)
    source_metadata = probe_media(source_path, settings)
    duration = source_metadata["duration_seconds"]
    if duration is not None and duration > settings.max_duration_seconds:
        raise MediaProcessingError(too_long(duration, settings.max_duration_seconds))
    if title is None:
        tags = source_metadata.get("tags") or {}
        title = recording_name(str(metadata_extra.get("original_filename") or ""), tags)
        uploader = uploader or tags.get("artist")

    full = shortage(job_dir, copy_and_draft_mb(duration))
    if full:
        cleanup_job_dir(job_dir)  # the recording is added again, so it need not take up room until then
        raise MediaProcessingError(full)

    analysis_path = job_dir / "analysis.wav"
    stage_callback("normalizing", "Making a copy to listen to and to play.", 76)
    with _processing_lock:
        try:
            normalize_audio(source_path, analysis_path, settings)
        except MediaProcessingError:
            analysis_path.unlink(missing_ok=True)  # half a copy may fill the disk, and is of no use
            raise
    progress_callback(96.0)

    normalized_metadata = probe_media(analysis_path, settings)
    metadata = {
        "job_id": job_id,
        "title": title,
        "uploader": uploader,
        "duration_seconds": duration,
        "source_audio_format": source_metadata["format_name"],
        "source_sample_rate": source_metadata["sample_rate"],
        "source_channel_count": source_metadata["channel_count"],
        "source_file": source_path.name,
        "normalized_wav": analysis_path.name,
        "normalized_sample_rate": normalized_metadata["sample_rate"],
        "normalized_channel_count": normalized_metadata["channel_count"],
        **dict(metadata_extra),
    }
    metadata_path = job_dir / "metadata.json"
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    progress_callback(100.0)

    return MediaResult(
        title=title,
        uploader=uploader,
        duration_seconds=duration,
        source_format=source_metadata["format_name"],
        sample_rate=source_metadata["sample_rate"],
        channel_count=source_metadata["channel_count"],
        source_file_name=source_path.name,
        normalized_file_name=analysis_path.name,
        files=(source_path.name, analysis_path.name, metadata_path.name),
    )


def probe_media(path: Path, settings: Settings) -> dict[str, Any]:
    require_binary(settings.ffprobe_binary, "ffprobe")
    command = [
        settings.ffprobe_binary,
        "-v",
        "error",
        "-show_entries",
        "format=duration,format_name:format_tags:stream=codec_type,sample_rate,channels:stream_tags",
        "-of",
        "json",
        str(path),
    ]
    completed = run_command(command, settings=settings, paths=(path,))
    try:
        payload = json.loads(completed.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise MediaProcessingError("ffprobe returned invalid media metadata.") from exc
    audio_stream = next(
        (
            stream
            for stream in payload.get("streams", [])
            if stream.get("codec_type") == "audio"
        ),
        None,
    )
    if not audio_stream:
        raise MediaProcessingError("The selected file does not contain an audio stream.")
    duration_raw = payload.get("format", {}).get("duration")
    sample_rate_raw = audio_stream.get("sample_rate")
    return {
        "duration_seconds": float(duration_raw) if duration_raw else None,
        "format_name": payload.get("format", {}).get("format_name"),
        "sample_rate": int(sample_rate_raw) if sample_rate_raw else None,
        "channel_count": (
            int(audio_stream["channels"]) if audio_stream.get("channels") else None
        ),
        "tags": tags_of(payload),
    }


def normalize_audio(source_path: Path, output_path: Path, settings: Settings) -> None:
    require_binary(settings.ffmpeg_binary, "FFmpeg")
    output_path.unlink(missing_ok=True)
    command = [
        settings.ffmpeg_binary,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(source_path),
        "-map",
        "0:a:0",
        "-vn",
        "-c:a",
        "pcm_s16le",
        "-ar",
        "44100",
        str(output_path),
    ]
    run_command(
        command,
        settings=settings,
        paths=(source_path, output_path),
    )
    if not output_path.is_file() or output_path.stat().st_size == 0:
        output_path.unlink(missing_ok=True)
        raise MediaProcessingError("FFmpeg did not produce the analysis WAV.")
    remove_offset(output_path)
    turn_cancelling_side(output_path)


def remove_offset(path: Path) -> bool:
    """Centre a WAV whose samples all lie beside zero, as some sound cards and old transfers record them.

    Nobody hears a constant offset, but every step that measures loudness counts it: the music seems loud and is
    not raised, drums go missing, and a recording of nothing seems to hold sound. Return whether one was removed.
    """
    try:
        with sf.SoundFile(path) as audio:
            total, squares, frames = np.zeros(audio.channels), np.zeros(audio.channels), 0
            for block in audio.blocks(blocksize=_BLOCK_FRAMES, dtype="int16", always_2d=True):
                block = block.astype(np.float64)
                total, squares, frames = total + block.sum(axis=0), squares + np.square(block).sum(axis=0), frames + len(block)
        if not frames:
            return False
        offset = total / frames
        rest = np.sqrt(np.maximum(0.0, squares / frames - offset**2))
        offset = np.where(np.abs(offset) > np.maximum(_LEAST_OFFSET, _OFFSET_SHARE * rest), np.rint(offset), 0).astype(np.int32)
        if not offset.any():
            return False
        _rewrite(path, lambda block: np.clip(block - offset, -32768, 32767).astype(np.int16))
    except (sf.SoundFileError, OSError):
        return False
    return True


def _rewrite(path: Path, change: Callable[[np.ndarray], np.ndarray]) -> None:
    """Put every block of a WAV through ``change``. The file is replaced only once the new one is whole."""
    changed = path.with_name(f"{path.stem}.changed.wav")
    try:
        with sf.SoundFile(path) as audio, sf.SoundFile(
            changed, "w", audio.samplerate, audio.channels, subtype=audio.subtype, format="WAV"
        ) as output:
            for block in audio.blocks(blocksize=_BLOCK_FRAMES, dtype="int16", always_2d=True):
                output.write(change(block))
        changed.replace(path)
    finally:
        changed.unlink(missing_ok=True)


def _upside_down_right(block: np.ndarray) -> np.ndarray:
    block[:, 1] = -np.maximum(block[:, 1], -32767)
    return block


def turn_cancelling_side(path: Path) -> bool:
    """Turn one side of a stereo WAV around when its two sides cancel each other.

    A cable wired backwards, or some microphones, record one side upside down.
    Every step that listens to both sides together, and a single loudspeaker,
    would then hear next to nothing. Return whether a side was turned.
    """
    try:
        with sf.SoundFile(path) as audio:
            if audio.channels != 2:
                return False
            together, apart = _registers_together_and_apart(audio)
        if apart.sum() <= together.sum():
            return False
        heard = apart + together > _HEARD_SHARE * (apart + together).sum()
        least = np.where(np.arange(len(apart)) < _LOW_REGISTERS, _LOW_RATIO, _OTHER_RATIO)
        if np.any(heard & (apart <= least * together)):
            return False
        _rewrite(path, _upside_down_right)
    except (sf.SoundFileError, OSError):
        return False
    return True


def _registers_together_and_apart(audio: sf.SoundFile) -> tuple[np.ndarray, np.ndarray]:
    """How much sound the two sides hold in each register, added up and taken from each other."""
    count = len(_REGISTERS_HZ) - 1
    together, apart = np.zeros(count), np.zeros(count)
    for block in audio.blocks(blocksize=_BLOCK_FRAMES, dtype="float64", always_2d=True):
        left, right = np.fft.rfft(block[:, 0]), np.fft.rfft(block[:, 1])
        register = np.digitize(np.fft.rfftfreq(len(block), 1.0 / audio.samplerate), _REGISTERS_HZ) - 1
        inside = (register >= 0) & (register < count)
        together += np.bincount(register[inside], np.abs(left + right)[inside] ** 2, count)
        apart += np.bincount(register[inside], np.abs(left - right)[inside] ** 2, count)
    return together, apart


def run_command(
    command: list[str],
    *,
    settings: Settings,
    paths: tuple[Path, ...] = (),
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            timeout=max(120, settings.max_duration_seconds * 2),
        )
    except FileNotFoundError as exc:
        raise MediaProcessingError(
            f"Required executable '{command[0]}' is not available on PATH."
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise MediaProcessingError("Media processing timed out.") from exc
    except subprocess.CalledProcessError as exc:
        detail = friendly_error(exc.stderr or exc.stdout or "", settings=settings, paths=paths)
        _LOGGER.warning("A media command failed: %s", detail)
        if _UNREADABLE.search(detail):
            raise MediaProcessingError(UNREADABLE_FILE) from exc
        raise MediaProcessingError(detail) from exc


def require_binary(binary: str, display_name: str) -> None:
    if Path(binary).is_file() or shutil.which(binary):
        return
    raise MediaProcessingError(
        f"{display_name} is unavailable. Install it and ensure '{binary}' is on PATH."
    )


def dependency_report(settings: Settings) -> dict[str, Any]:
    return {
        "ffmpeg": bool(Path(settings.ffmpeg_binary).is_file() or shutil.which(settings.ffmpeg_binary)),
        "ffprobe": bool(Path(settings.ffprobe_binary).is_file() or shutil.which(settings.ffprobe_binary)),
        "data_directory_writable": _directory_is_writable(settings.data_dir),
    }


def _directory_is_writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / f".write-check-{uuid4().hex}"
        probe.write_bytes(b"ok")
        probe.unlink()
        return True
    except OSError:
        return False


def secure_job_dir(settings: Settings, job_id: str, *, create: bool = False) -> Path:
    if not re.fullmatch(r"[a-f0-9]{32}", job_id):
        raise MediaProcessingError("Invalid job identifier.")
    root = settings.exports_dir.resolve()
    job_dir = (root / job_id).resolve()
    if root not in job_dir.parents:
        raise MediaProcessingError("Invalid job directory.")
    if create:
        job_dir.mkdir(parents=True, exist_ok=False)
    return job_dir


def resolve_job_file(job_dir: Path, file_name: str) -> Path:
    if Path(file_name).name != file_name:
        raise MediaProcessingError("Invalid stored file name.")
    candidate = (job_dir / file_name).resolve()
    if job_dir.resolve() not in candidate.parents:
        raise MediaProcessingError("Invalid stored file path.")
    return candidate


def earlier_copy(path: Path, records: Iterable[Mapping[str, Any]], settings: Settings) -> Mapping[str, Any] | None:
    """The uploaded recording that was made of the very same file, whatever its name. One that failed does not count."""
    size = path.stat().st_size
    for record in records:
        if record["source_type"] != "upload" or not record["source_file_name"] or "failed" in (record["status"], record["preparation_status"]):
            continue
        try:
            saved = resolve_job_file(secure_job_dir(settings, record["id"]), record["source_file_name"])
            if saved.stat().st_size == size and filecmp.cmp(path, saved, shallow=False):
                return record
        except (OSError, MediaProcessingError):
            continue  # gone, or not readable: then it is no copy to point to
    return None


def cleanup_job_dir(job_dir: Path) -> None:
    if not job_dir.exists():
        return
    shutil.rmtree(job_dir, ignore_errors=True)


def friendly_error(
    error: Exception | str,
    *,
    settings: Settings,
    paths: tuple[Path, ...] = (),
) -> str:
    message = str(error).strip() or "Media processing failed."
    replacements = [settings.data_dir.resolve(), *[path.resolve() for path in paths]]
    message = redact_local_paths(
        message, paths=tuple(replacements), replacement="<local media>"
    )
    message = re.sub(r"\s+", " ", message).strip()
    return message[-800:]


def redact_local_paths(
    value: str, *, paths: tuple[Path, ...] = (), replacement: str = "[redacted]"
) -> str:
    """Redact whole paths before replacing a root can hide its path grammar.

    Spaces, commas and semicolons are legal in filenames. Quoting or a colon
    separates diagnostics; ambiguous unquoted prose is redacted with the path.
    This is string sanitization only, never a filesystem access or resolver.
    """
    # Quotes make even punctuation-rich filenames unambiguous. Handle them
    # before generic diagnostic delimiters or root substitutions can split it.
    # Use the last matching quote on the line: an apostrophe in O'Connor is
    # legal path content, not permission to expose the remainder of the name.
    value = re.sub(
        r'''(?i)(["'])(?:[a-z]:[\\/]|\\\\|/)[^\r\n]*\1''',
        lambda match: match.group(1) + replacement + match.group(1),
        value,
    )
    # Do not eat the letter of a following drive prefix in a multi-path
    # diagnostic. It would leave ':\\...' and make that second path invisible.
    tail = r'''(?:(?![A-Za-z]:[\\/])[^:\r\n])*'''
    variants = {
        variant
        for path in paths
        for variant in (str(path), str(path).replace("\\", "/"))
        if str(path)
    }
    for path in sorted(variants, key=len, reverse=True):
        # A full known filename wins over its shorter parent. Consume a
        # descendant as one unit, including mixed Windows/POSIX separators.
        pattern = (
            re.escape(path) + r'''(?=$|[\\/\s:"';,<>\]])(?:[\\/]''' + tail + ")?"
        )
        windows_path = bool(re.match(r"(?i)^[a-z]:[\\/]|^\\\\", path))
        value = re.sub(
            pattern, lambda _match: replacement, value,
            flags=re.IGNORECASE if windows_path else 0,
        )
    return re.sub(
        r"(?i)(?:\b[a-z]:[\\/]|\\\\|(?<![:\w])/)" + tail,
        lambda _match: replacement,
        value,
    )


def generated_source_name(extension: str) -> str:
    normalized = extension.lower()
    if not normalized.startswith("."):
        normalized = f".{normalized}"
    return f"source-{uuid4().hex}{normalized}"
