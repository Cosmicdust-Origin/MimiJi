"""A zip with the logs and the environment report, for when something needs a second look."""

from __future__ import annotations

import platform
import re
import sys
import zipfile
from pathlib import Path

from .appinfo import APP_NAME, APP_VERSION

LOG_NAMES = ("app.log", "app.log.1", "app.log.2", "app.log.3")
REPORT_NAME = "diagnostics.json"


def _home_variants(home: Path) -> list[str]:
    text = str(home)
    return list(dict.fromkeys([text, text.replace("\\", "/"), text.replace("\\", "\\\\")]))


def redact(text: str, home: Path) -> str:
    """Replace the user's home folder (and so the Windows account name) with a placeholder."""

    for variant in _home_variants(home):
        text = re.sub(re.escape(variant), "%USERPROFILE%", text, flags=re.IGNORECASE)
    return text


def _about(home: Path) -> str:
    lines = [
        f"{APP_NAME} {APP_VERSION}",
        f"Python {sys.version.split()[0]}",
        f"OS {platform.platform()}",
        "The Windows user folder is shown as %USERPROFILE% in every file of this archive.",
        "File and folder names of your videos and subtitles may still appear in the logs.",
    ]
    return redact("\n".join(lines) + "\n", home)


def build_bundle(
    destination: Path,
    *,
    data_dir: Path,
    log_dir: Path,
    home: Path | None = None,
) -> list[str]:
    """Write the archive and return the names of the files inside it."""

    home = home or Path.home()
    names: list[str] = []
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.writestr("about.txt", _about(home))
        names.append("about.txt")
        for name in LOG_NAMES:
            path = log_dir / name
            if path.is_file():
                text = path.read_text("utf-8", errors="replace")
                archive.writestr(f"logs/{name}", redact(text, home))
                names.append(f"logs/{name}")
        report = data_dir / REPORT_NAME
        if report.is_file():
            text = report.read_text("utf-8", errors="replace")
            archive.writestr(REPORT_NAME, redact(text, home))
            names.append(REPORT_NAME)
    return names
