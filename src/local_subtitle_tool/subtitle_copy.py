"""Copy the final subtitle next to the video so that a player picks it up by name."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from .app_logging import get_logger
from .core import JobConfig, JobManifest, JobPaths

_logger = get_logger(__name__)

MODE_OFF = "off"
MODE_PLAIN = "plain"  # <video name>.srt
MODE_TAGGED = "tagged"  # <video name>.<language>.srt
COPY_MODES = (MODE_OFF, MODE_PLAIN, MODE_TAGGED)
MANIFEST_KEY = "video_side_subtitle"

STATUS_OFF = "off"
STATUS_COPIED = "copied"
STATUS_UNCHANGED = "unchanged"
STATUS_FOREIGN = "foreign"  # a file we did not write is already there: left alone
STATUS_MISSING = "missing"
STATUS_ERROR = "error"


@dataclass(frozen=True, slots=True)
class CopyOutcome:
    status: str
    path: Path | None = None
    detail: str = ""


def beside_video_path(config: JobConfig, mode: str) -> Path | None:
    """Where the copy goes for ``mode`` (None when copying is off)."""

    video = config.video_path
    if mode == MODE_PLAIN:
        return video.with_name(f"{video.stem}.srt")
    if mode == MODE_TAGGED:
        return video.with_name(f"{video.stem}.{config.direction.target}.srt")
    return None


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_beside_video(config: JobConfig, mode: str) -> CopyOutcome:
    """Copy the final subtitle of ``config`` next to its video.

    A file that is already at the target is replaced only when this app wrote it (its hash
    is the one recorded for this job) or when it already has the same content. Anything
    else is somebody's own subtitle and stays untouched.
    """

    target = beside_video_path(config, mode)
    if target is None:
        return CopyOutcome(STATUS_OFF)
    source = JobPaths(config).ko_srt
    if not source.is_file():
        return CopyOutcome(STATUS_MISSING, target, "최종 자막 파일이 없습니다.")
    try:
        data = source.read_bytes()
        new_digest = hashlib.sha256(data).hexdigest()
        manifest = JobManifest.load_or_create(config)
        recorded = manifest.stats.get(MANIFEST_KEY) or {}
        if target.exists():
            current = _digest(target)
            if current == new_digest:
                return CopyOutcome(STATUS_UNCHANGED, target)
            ours = recorded.get("path") == str(target) and recorded.get("sha256") == current
            if not ours:
                return CopyOutcome(STATUS_FOREIGN, target)
        temporary = target.with_name(target.name + ".tmp")
        temporary.write_bytes(data)
        os.replace(temporary, target)
        manifest.stats[MANIFEST_KEY] = {"path": str(target), "sha256": new_digest}
        manifest.save()
    except OSError as exc:
        _logger.warning("영상 옆에 자막을 복사하지 못했습니다: %s", exc)
        return CopyOutcome(STATUS_ERROR, target, str(exc))
    return CopyOutcome(STATUS_COPIED, target)
