"""Only one MimiJi window per data folder.

Every window reads and writes the same job list and queue, and starting a second one
resets the queue items the first is working on. Versions before 0.11.3 take no lock, so
they are not detected.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QLockFile

from .app_logging import get_logger

_logger = get_logger("gui")

LOCK_NAME = "gui.lock"


class AlreadyRunning(RuntimeError):
    pass


def acquire_instance_lock(data_dir: Path) -> QLockFile:
    """The lock to keep for the life of the window.

    Raises AlreadyRunning while another running process holds it. A lock left behind by
    a process that no longer exists is taken over.
    """

    lock = QLockFile(str(data_dir / LOCK_NAME))
    # A translation can run for hours: only a dead owner makes the lock stale, never age.
    lock.setStaleLockTime(0)
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        _logger.warning("실행 잠금 폴더를 만들지 못했습니다.", exc_info=True)
        return lock
    if lock.tryLock(100):
        return lock
    if lock.error() == QLockFile.LockError.LockFailedError:
        raise AlreadyRunning(str(data_dir))
    # A lock that cannot be written must not keep the only window from starting.
    _logger.warning("실행 잠금을 만들지 못했습니다: %s", lock.error())
    return lock
