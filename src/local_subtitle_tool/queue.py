from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from .core import JobConfig, atomic_write_json
from .diagnostics import app_data_dir

QUEUE_SCHEMA_VERSION = 1
MAX_QUEUE_ITEMS = 20


class QueueStoreError(RuntimeError):
    pass


class QueueItemStatus(StrEnum):
    WAITING = "waiting"
    RUNNING = "running"
    REVIEW = "review"
    BLOCKED = "blocked"
    COMPLETED = "completed"


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _video_key(config: JobConfig) -> tuple[str, str]:
    return str(config.video_path).casefold(), config.language_pair


def _output_key(config: JobConfig) -> tuple[str, str, str]:
    # Directions added in 0.11.0 write their own file names, so they can share an
    # output folder and title with another subtitle language.
    return (
        str(config.output_dir).casefold(),
        config.code.casefold(),
        config.direction.identity_suffix,
    )


@dataclass(slots=True)
class QueueItem:
    item_id: str
    config: dict[str, Any]
    status: str
    added_at: str
    updated_at: str
    started_at: str | None = None
    completed_at: str | None = None
    error: str | None = None

    @classmethod
    def create(cls, config: JobConfig) -> QueueItem:
        now = _now()
        return cls(
            item_id=uuid.uuid4().hex,
            config=config.to_dict(),
            status=QueueItemStatus.WAITING.value,
            added_at=now,
            updated_at=now,
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> QueueItem:
        try:
            config = JobConfig.from_dict(dict(data["config"]))
            status = QueueItemStatus(str(data["status"])).value
        except (KeyError, TypeError, ValueError) as exc:
            raise QueueStoreError(f"작업 큐 항목을 해석할 수 없습니다: {exc}") from exc
        return cls(
            item_id=str(data["item_id"]),
            config=config.to_dict(),
            status=status,
            added_at=str(data["added_at"]),
            updated_at=str(data.get("updated_at") or data["added_at"]),
            started_at=str(data["started_at"]) if data.get("started_at") else None,
            completed_at=(
                str(data["completed_at"]) if data.get("completed_at") else None
            ),
            error=str(data["error"]) if data.get("error") else None,
        )

    def job_config(self) -> JobConfig:
        return JobConfig.from_dict(self.config)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class JobQueue:
    """Persistent, strictly serial queue of independent subtitle jobs."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (app_data_dir() / "queue.json")
        self.active = False
        self.current_item_id: str | None = None
        self.paused_reason: str | None = None
        self.items: list[QueueItem] = []
        self._load()

    def _load(self) -> None:
        if not self.path.is_file():
            return
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise QueueStoreError(f"작업 큐를 읽을 수 없습니다: {exc}") from exc
        if not isinstance(payload, dict):
            raise QueueStoreError("작업 큐의 최상위 값이 객체가 아닙니다.")
        try:
            version = int(payload.get("schema_version", 0))
        except (TypeError, ValueError) as exc:
            raise QueueStoreError("작업 큐 스키마 버전을 해석할 수 없습니다.") from exc
        if version != QUEUE_SCHEMA_VERSION:
            raise QueueStoreError(f"지원하지 않는 작업 큐 형식입니다: {version}")
        raw_items = payload.get("items", [])
        if not isinstance(raw_items, list):
            raise QueueStoreError("작업 큐의 items 값이 배열이 아닙니다.")
        items = [QueueItem.from_dict(dict(item)) for item in raw_items]
        if sum(item.status != QueueItemStatus.COMPLETED for item in items) > MAX_QUEUE_ITEMS:
            raise QueueStoreError(f"미완료 작업은 최대 {MAX_QUEUE_ITEMS}개만 저장할 수 있습니다.")
        item_ids = [item.item_id for item in items]
        if len(item_ids) != len(set(item_ids)):
            raise QueueStoreError("작업 큐 항목 ID가 중복되었습니다.")
        current_item_id = payload.get("current_item_id")
        if current_item_id is not None and str(current_item_id) not in item_ids:
            raise QueueStoreError("현재 작업 큐 항목을 찾을 수 없습니다.")
        self.items = items
        self.active = bool(payload.get("active", False))
        self.current_item_id = str(current_item_id) if current_item_id else None
        self.paused_reason = (
            str(payload["paused_reason"]) if payload.get("paused_reason") else None
        )

    def _save(self) -> None:
        atomic_write_json(
            self.path,
            {
                "schema_version": QUEUE_SCHEMA_VERSION,
                "active": self.active,
                "current_item_id": self.current_item_id,
                "paused_reason": self.paused_reason,
                "items": [item.to_dict() for item in self.items],
            },
        )

    def recover_interrupted(self) -> bool:
        """Pause a queue left running by a previous app process."""

        changed = self.active
        for item in self.items:
            if item.status in {QueueItemStatus.RUNNING, QueueItemStatus.REVIEW}:
                item.status = QueueItemStatus.WAITING.value
                item.updated_at = _now()
                changed = True
        if changed:
            self.active = False
            self.current_item_id = None
            self.paused_reason = "앱이 다시 시작되어 작업 큐를 일시정지했습니다."
            self._save()
        return changed

    @property
    def current(self) -> QueueItem | None:
        if self.current_item_id is None:
            return None
        return next(
            (item for item in self.items if item.item_id == self.current_item_id),
            None,
        )

    @property
    def waiting_count(self) -> int:
        return sum(item.status == QueueItemStatus.WAITING for item in self.items)

    @property
    def pending_count(self) -> int:
        return sum(item.status != QueueItemStatus.COMPLETED for item in self.items)

    def output_taken(self, config: JobConfig) -> bool:
        """Whether a queued job already writes the result files ``config`` would."""

        key = _output_key(config)
        return any(_output_key(item.job_config()) == key for item in self.items)

    def add(self, config: JobConfig) -> QueueItem:
        if self.pending_count >= MAX_QUEUE_ITEMS:
            raise QueueStoreError(f"작업 큐에는 최대 {MAX_QUEUE_ITEMS}개까지 넣을 수 있습니다.")
        for item in self.items:
            queued = item.job_config()
            if _video_key(queued) == _video_key(config):
                raise QueueStoreError("같은 영상과 언어 방향의 작업이 이미 작업 큐에 있습니다.")
            if _output_key(queued) == _output_key(config):
                raise QueueStoreError(
                    "같은 출력 폴더와 작품 제목을 사용하는 작업이 이미 큐에 있습니다."
                )
        item = QueueItem.create(config)
        self.items.append(item)
        self._save()
        return item

    def get(self, item_id: str) -> QueueItem:
        item = next((item for item in self.items if item.item_id == item_id), None)
        if item is None:
            raise QueueStoreError(f"작업 큐 항목을 찾을 수 없습니다: {item_id}")
        return item

    def start(self) -> None:
        self.active = True
        self.paused_reason = None
        self._save()

    def pause(self, reason: str | None = None) -> None:
        self.active = False
        self.paused_reason = reason or "사용자가 작업 큐를 일시정지했습니다."
        self._save()

    def next_waiting(self) -> QueueItem | None:
        return next(
            (item for item in self.items if item.status == QueueItemStatus.WAITING),
            None,
        )

    def mark_running(self, item_id: str) -> QueueItem:
        item = self.get(item_id)
        if self.current_item_id not in {None, item_id}:
            raise QueueStoreError("다른 작업 큐 항목이 이미 실행 중입니다.")
        if item.status not in {
            QueueItemStatus.WAITING,
            QueueItemStatus.BLOCKED,
            QueueItemStatus.REVIEW,
        }:
            raise QueueStoreError("대기 또는 중단 상태의 작업만 시작할 수 있습니다.")
        now = _now()
        item.status = QueueItemStatus.RUNNING.value
        item.started_at = item.started_at or now
        item.updated_at = now
        item.error = None
        self.current_item_id = item_id
        self._save()
        return item

    def mark_review(self, item_id: str, message: str) -> None:
        item = self.get(item_id)
        item.status = QueueItemStatus.REVIEW.value
        item.updated_at = _now()
        item.error = message
        self.current_item_id = item_id
        self._save()

    def mark_blocked(self, item_id: str, message: str) -> None:
        item = self.get(item_id)
        item.status = QueueItemStatus.BLOCKED.value
        item.updated_at = _now()
        item.error = message
        self.current_item_id = item_id
        self.active = False
        self.paused_reason = message
        self._save()

    def set_aside(self, item_id: str, message: str) -> None:
        """Keep a failed item for later without stopping the rest of the queue."""

        item = self.get(item_id)
        item.status = QueueItemStatus.BLOCKED.value
        item.updated_at = _now()
        item.error = message
        if self.current_item_id == item_id:
            self.current_item_id = None
        self._save()

    def retry(self, item_id: str) -> QueueItem:
        """Put a blocked item back as the next one to run."""

        item = self.get(item_id)
        if item.status != QueueItemStatus.BLOCKED:
            raise QueueStoreError("막힌 작업만 다시 시도할 수 있습니다.")
        item.status = QueueItemStatus.WAITING.value
        item.updated_at = _now()
        item.error = None
        if self.current_item_id == item_id:
            self.current_item_id = None
        self.items.remove(item)
        first = self.next_waiting()
        self.items.insert(self.items.index(first) if first else len(self.items), item)
        self._save()
        return item

    def retry_set_aside(self) -> None:
        """Every blocked item waits again; for a start with nothing else left to run."""

        for item in self.items:
            if item.status == QueueItemStatus.BLOCKED:
                item.status = QueueItemStatus.WAITING.value
                item.updated_at = _now()
                item.error = None
        self.current_item_id = None
        self._save()

    @property
    def blocked_count(self) -> int:
        return sum(item.status == QueueItemStatus.BLOCKED for item in self.items)

    def retry_blocked(self) -> QueueItem | None:
        item = self.current
        if item is None or item.status != QueueItemStatus.BLOCKED:
            return None
        item.status = QueueItemStatus.WAITING.value
        item.updated_at = _now()
        item.error = None
        self.current_item_id = None
        self._save()
        return item

    def mark_completed(self, item_id: str) -> None:
        item = self.get(item_id)
        now = _now()
        item.status = QueueItemStatus.COMPLETED.value
        item.updated_at = now
        item.completed_at = now
        item.error = None
        if self.current_item_id == item_id:
            self.current_item_id = None
        self._save()

    def move(self, item_id: str, offset: int) -> None:
        item = self.get(item_id)
        if item.status != QueueItemStatus.WAITING:
            raise QueueStoreError("대기 중인 작업만 순서를 바꿀 수 있습니다.")
        index = self.items.index(item)
        target = index + offset
        if target < 0 or target >= len(self.items):
            return
        other = self.items[target]
        if other.status != QueueItemStatus.WAITING:
            return
        self.items[index], self.items[target] = self.items[target], self.items[index]
        self._save()

    def move_to(self, item_id: str, waiting_index: int) -> None:
        """Move one waiting item to an absolute position among waiting items.

        Running, review, blocked and completed rows keep their persisted slots.  The
        waiting rows are reordered inside those slots so a drag gesture can never move
        the current job or disturb queue history.
        """

        item = self.get(item_id)
        if item.status != QueueItemStatus.WAITING:
            raise QueueStoreError("대기 중인 작업만 순서를 바꿀 수 있습니다.")
        waiting_positions = [
            index
            for index, queued in enumerate(self.items)
            if queued.status == QueueItemStatus.WAITING
        ]
        waiting_items = [self.items[index] for index in waiting_positions]
        if len(waiting_items) < 2:
            return
        source = waiting_items.index(item)
        target = max(0, min(int(waiting_index), len(waiting_items) - 1))
        if source == target:
            return
        waiting_items.insert(target, waiting_items.pop(source))
        for position, queued in zip(waiting_positions, waiting_items, strict=True):
            self.items[position] = queued
        self._save()

    def remove(self, item_id: str) -> QueueItem:
        item = self.get(item_id)
        if item.status in {
            QueueItemStatus.RUNNING,
            QueueItemStatus.REVIEW,
        }:
            raise QueueStoreError("현재 처리 중인 큐 항목은 제거할 수 없습니다.")
        if item_id == self.current_item_id:
            self.current_item_id = None
        self.items.remove(item)
        self._save()
        return item

    def clear_completed(self) -> int:
        before = len(self.items)
        self.items = [
            item for item in self.items if item.status != QueueItemStatus.COMPLETED
        ]
        removed = before - len(self.items)
        if removed:
            self._save()
        return removed

    def clear_completed_before(self, cutoff: datetime) -> int:
        """Drop completed items that finished before ``cutoff`` (the work itself stays)."""

        def old(item: QueueItem) -> bool:
            if item.status != QueueItemStatus.COMPLETED:
                return False
            try:
                finished = datetime.fromisoformat(item.completed_at or item.updated_at)
            except ValueError:
                return False
            if finished.tzinfo is None:
                finished = finished.replace(tzinfo=UTC)
            return finished < cutoff

        before = len(self.items)
        self.items = [item for item in self.items if not old(item)]
        removed = before - len(self.items)
        if removed:
            self._save()
        return removed

    def finish_if_empty(self) -> bool:
        if self.active and self.next_waiting() is None and self.current is None:
            self.active = False
            self.paused_reason = None
            self._save()
            return True
        return False
