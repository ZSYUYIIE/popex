from __future__ import annotations

import os
import platform
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


DEFAULT_ALLOWED_HOSTS = (
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
)
SUPPORTED_MEDIA_EXTENSIONS = (
    # What recorders, editors and shops write.
    ".mp3", ".wav", ".flac", ".aif", ".aiff", ".aifc", ".m4a", ".m4b", ".aac", ".caf", ".ogg", ".oga", ".opus", ".mka", ".mp2", ".wma",
    # What phones and their messages hold.
    ".amr", ".3gp", ".3ga",
    # Films, for their sound.
    ".mp4", ".m4v", ".mov", ".webm", ".mkv", ".avi",
)  # fmt: skip
_STEM_CONFIGURATION_ERROR = (
    "Trusted stem-separation configuration is invalid."
)


def data_dir_from_env() -> Path:
    return Path(os.getenv("POPEX_DATA_DIR", "data")).expanduser().resolve()


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    allowed_hosts: tuple[str, ...]
    max_duration_seconds: int
    max_filesize_mb: int
    max_upload_mb: int
    audio_quality: str
    ffmpeg_binary: str = "ffmpeg"
    ffprobe_binary: str = "ffprobe"
    audio_analysis_enabled: bool = False
    audio_analysis_version: str = "baseline-librosa-v1"
    audio_analysis_timeout_seconds: int = 300
    audio_silence_rms_threshold: float = 0.0001
    stem_separation_enabled: bool = False
    stem_separation_version: str = "demucs-worker-v3"
    stem_separation_worker_executable: Path | None = None
    stem_separation_runtime_lock: Path | None = None
    stem_separation_cache_dir: Path | None = None
    stem_separation_runtime_profile: str | None = None
    stem_separation_device: str = "cpu"
    stem_separation_timeout_seconds: int = 3600
    stem_separation_configuration_error: str | None = None
    # True when separation was turned on because its runtime was found where
    # the PopEx installer puts it, rather than by STEM_SEPARATION_ENABLED.
    stem_separation_detected: bool = False
    # Names besides this computer's own under which PopEx answers, such as one of a reverse proxy.
    server_names: tuple[str, ...] = ()

    @property
    def database_path(self) -> Path:
        return self.data_dir / "popex.sqlite3"

    @property
    def exports_dir(self) -> Path:
        return self.data_dir / "exports"

    @property
    def max_filesize_bytes(self) -> int:
        return self.max_filesize_mb * 1024 * 1024

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        probe = self.data_dir / ".popex-write-test"
        try:
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
        except OSError as exc:
            raise RuntimeError(
                f"PopEx data directory is not writable: {self.data_dir}"
            ) from exc

    @classmethod
    def from_env(cls) -> "Settings":
        hosts = tuple(
            host.strip().lower()
            for host in os.getenv(
                "POPEX_ALLOWED_HOSTS", ",".join(DEFAULT_ALLOWED_HOSTS)
            ).split(",")
            if host.strip()
        )
        data_dir = data_dir_from_env()
        explicit = os.getenv("STEM_SEPARATION_ENABLED")
        # Without an explicit choice, a runtime installed by the PopEx installer
        # in its default place turns separation on. An explicit false wins.
        detected = installed_separation_runtime() if not (explicit or "").strip() else None
        stem_separation_enabled = _boolean("STEM_SEPARATION_ENABLED", False) or detected is not None
        stem_settings = _stem_separation_env(
            data_dir,
            enabled=stem_separation_enabled,
            detected=detected,
        )
        return cls(
            data_dir=data_dir,
            server_names=tuple(
                name.strip().lower() for name in os.getenv("POPEX_SERVER_NAMES", "").split(",") if name.strip()
            ),
            allowed_hosts=hosts or DEFAULT_ALLOWED_HOSTS,
            max_duration_seconds=_positive_int("POPEX_MAX_DURATION_SECONDS", 1800),
            max_filesize_mb=_positive_int("POPEX_MAX_FILESIZE_MB", 250),
            max_upload_mb=_positive_int("POPEX_MAX_UPLOAD_MB", 500),
            audio_quality=os.getenv("POPEX_AUDIO_QUALITY", "192").strip() or "192",
            ffmpeg_binary=os.getenv("POPEX_FFMPEG_BINARY", "ffmpeg").strip()
            or "ffmpeg",
            ffprobe_binary=os.getenv("POPEX_FFPROBE_BINARY", "ffprobe").strip()
            or "ffprobe",
            audio_analysis_enabled=_boolean("AUDIO_ANALYSIS_ENABLED", True),
            audio_analysis_version=os.getenv(
                "AUDIO_ANALYSIS_VERSION", "baseline-librosa-v1"
            ).strip()
            or "baseline-librosa-v1",
            audio_analysis_timeout_seconds=_positive_int(
                "AUDIO_ANALYSIS_TIMEOUT_SECONDS", 300
            ),
            audio_silence_rms_threshold=_positive_float(
                "AUDIO_SILENCE_RMS_THRESHOLD", 0.0001
            ),
            stem_separation_enabled=stem_separation_enabled,
            stem_separation_detected=detected is not None,
            **stem_settings,
        )


# The installers' default runtime folders, one per supported platform profile.
WINDOWS_RUNTIME_PROFILE = "windows-x86_64-cpu-cpython313"
LINUX_RUNTIME_PROFILE = "linux-x86_64-cpu-cpython313"


def _is_x86_64(machine: str) -> bool:
    return machine.strip().lower() in {"x86_64", "amd64"}


def separation_setup_command(system: str | None = None, machine: str | None = None) -> str | None:
    """The one-time install command for this computer, or ``None`` when no profile fits."""
    system = sys.platform if system is None else system
    machine = platform.machine() if machine is None else machine
    if not _is_x86_64(machine):
        return None
    if system == "win32":
        return r"pwsh -File scripts\install_demucs_windows_cpu.ps1"
    if system.startswith("linux"):
        return "bash scripts/install_demucs_linux_cpu.sh"
    return None


def installed_separation_runtime(
    environ: Any = None, system: str | None = None, machine: str | None = None
) -> dict[str, Any] | None:
    """Worker, lock and profile of a runtime installed in the installer's default folder.

    Only the fixed default layouts of ``scripts/install_demucs_windows_cpu.ps1``
    and ``scripts/install_demucs_linux_cpu.sh`` are checked; nothing comes from a
    web request. Returns ``None`` unless both the worker and its lock exist.
    """
    environ = os.environ if environ is None else environ
    system = sys.platform if system is None else system
    machine = platform.machine() if machine is None else machine
    if not _is_x86_64(machine):
        return None
    try:
        if system == "win32":
            base = (environ.get("LOCALAPPDATA") or "").strip()
            if not base:
                return None
            root = Path(base) / "PopEx" / "runtimes" / WINDOWS_RUNTIME_PROFILE
            worker = root / "venv" / "Scripts" / "popex-demucs-worker.exe"
            profile = WINDOWS_RUNTIME_PROFILE
        elif system.startswith("linux"):
            custom = (environ.get("POPEX_DEMUCS_LINUX_CPU_DIR") or "").strip()
            if custom:
                root = Path(custom).expanduser()
            else:
                data_home = (environ.get("XDG_DATA_HOME") or "").strip()
                home = (environ.get("HOME") or "").strip()
                if not data_home and not home:
                    return None
                root = (Path(data_home) if data_home else Path(home) / ".local" / "share") / "popex" / "runtimes" / LINUX_RUNTIME_PROFILE
            worker = root / "venv" / "bin" / "popex-demucs-worker"
            profile = LINUX_RUNTIME_PROFILE
        else:
            return None
        lock = root / "runtime-lock.json"
        if worker.is_file() and lock.is_file():
            return {"worker": worker.resolve(), "lock": lock.resolve(), "profile": profile}
    except (OSError, ValueError):
        return None
    return None


def _stem_separation_env(
    data_dir: Path, *, enabled: bool, detected: dict[str, Any] | None = None
) -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "stem_separation_version": "demucs-worker-v3",
        "stem_separation_worker_executable": None,
        "stem_separation_runtime_lock": None,
        "stem_separation_cache_dir": None,
        "stem_separation_runtime_profile": None,
        "stem_separation_device": "cpu",
        "stem_separation_timeout_seconds": 3600,
        "stem_separation_configuration_error": None,
    }
    if enabled is not True:
        # Runtime-only values are deliberately ignored while the optional stage is
        # disabled. Stale machine-local paths must not break ingestion or analysis.
        return defaults

    try:
        cache_dir = _optional_path("STEM_SEPARATION_CACHE_DIR")
        if cache_dir is None:
            cache_dir = data_dir / "runtime-cache" / "demucs"
        return {
            "stem_separation_version": os.getenv(
                "STEM_SEPARATION_VERSION", "demucs-worker-v3"
            ).strip()
            or "demucs-worker-v3",
            "stem_separation_worker_executable": _optional_path(
                "STEM_SEPARATION_WORKER_EXECUTABLE"
            )
            or (detected or {}).get("worker"),
            "stem_separation_runtime_lock": _optional_path(
                "STEM_SEPARATION_RUNTIME_LOCK"
            )
            or (detected or {}).get("lock"),
            "stem_separation_cache_dir": cache_dir,
            "stem_separation_runtime_profile": _optional_string(
                "STEM_SEPARATION_RUNTIME_PROFILE"
            )
            or (detected or {}).get("profile"),
            "stem_separation_device": _device("STEM_SEPARATION_DEVICE", "cpu"),
            "stem_separation_timeout_seconds": _positive_int(
                "STEM_SEPARATION_TIMEOUT_SECONDS", 3600
            ),
            "stem_separation_configuration_error": None,
        }
    except (OSError, RuntimeError, ValueError):
        # The optional runtime must never prevent the required application from
        # starting. SeparationService maps this marker to a safe unavailable state.
        return {
            **defaults,
            "stem_separation_cache_dir": data_dir / "runtime-cache" / "demucs",
            "stem_separation_configuration_error": _STEM_CONFIGURATION_ERROR,
        }


def _positive_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be an integer") from exc
    if value <= 0:
        raise RuntimeError(f"{name} must be greater than zero")
    return value


def _positive_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a number") from exc
    if value <= 0:
        raise RuntimeError(f"{name} must be greater than zero")
    return value


def _boolean(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise RuntimeError(f"{name} must be true or false")


def _optional_string(name: str) -> str | None:
    raw = os.getenv(name)
    if raw is None:
        return None
    value = raw.strip()
    return value or None


def _optional_path(name: str) -> Path | None:
    value = _optional_string(name)
    if value is None:
        return None
    if "\x00" in value:
        raise RuntimeError(f"{name} must be a valid local path")
    return Path(value).expanduser().resolve(strict=False)


def _device(name: str, default: str) -> str:
    value = os.getenv(name, default).strip().lower() or default
    if value not in {"cpu", "cuda", "mps"}:
        raise RuntimeError(f"{name} must be cpu, cuda, or mps")
    return value
