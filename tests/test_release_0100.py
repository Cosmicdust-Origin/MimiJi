"""MimiJi 0.10.0: persistent, strictly serial subtitle queue."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication

from local_subtitle_tool.bridge import AppBridge
from local_subtitle_tool.core import JobConfig
from local_subtitle_tool.jobs import JobRegistry
from local_subtitle_tool.providers import ProviderError, ProviderFailureKind
from local_subtitle_tool.queue import JobQueue, QueueItemStatus
from local_subtitle_tool.subtitles import ValidationResult
from local_subtitle_tool.translator import TranslationReviewRequired


def _validation(*, ok: bool = True) -> ValidationResult:
    return ValidationResult(
        ok=ok,
        ja_cues=1,
        ko_cues=1,
        timing_mismatches=0,
        overlaps=0,
        reversals=0,
        japanese_residue=0,
        forbidden_markers=0,
        junk_fragments=0,
        goodnight_false_positives=0,
        duration_overruns=0,
    )


class Release0100Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        QQuickStyle.setStyle("Basic")
        cls.app = QApplication.instance() or QApplication([])

    def _config(self, root: Path, code: str) -> JobConfig:
        video = root / f"{code}.mp4"
        video.touch()
        return JobConfig(video_path=video, code=code, output_dir=root / "output")

    def _bridge(self, root: Path, queue: JobQueue) -> AppBridge:
        return AppBridge(
            settings=QSettings(str(root / "settings.ini"), QSettings.Format.IniFormat),
            registry=JobRegistry(root / "registry"),
            queue=queue,
            auto_diagnose=False,
        )

    def test_completed_job_starts_the_next_job_without_overlap(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            queue = JobQueue(root / "queue.json")
            first = self._config(root, "A")
            second = self._config(root, "B")
            queue.add(first)
            queue.add(second)
            bridge = self._bridge(root, queue)
            starts: list[JobConfig] = []

            def fake_start(config: JobConfig, **_kwargs: object) -> None:
                self.assertFalse(bridge._busy)
                starts.append(config)
                bridge._active_config = config
                bridge._busy = True

            with (
                patch.object(bridge, "_start_job", side_effect=fake_start),
                patch.object(bridge, "_load_results"),
                patch.object(bridge, "refreshJobs"),
                patch(
                    "local_subtitle_tool.bridge.QTimer.singleShot",
                    side_effect=lambda _delay, callback: callback(),
                ),
                patch("local_subtitle_tool.bridge._play_completion_sound") as sound,
            ):
                bridge.startQueue()
                self.assertEqual([item.code for item in starts], ["A"])
                bridge._finish_operation("job", (first, _validation()), None)
                self.assertEqual([item.code for item in starts], ["A", "B"])
                self.assertEqual(queue.items[0].status, QueueItemStatus.COMPLETED)
                self.assertEqual(queue.items[1].status, QueueItemStatus.RUNNING)
                bridge._finish_operation("job", (second, _validation()), None)

            self.assertFalse(queue.active)
            self.assertTrue(all(item.status == QueueItemStatus.COMPLETED for item in queue.items))
            self.assertEqual(bridge.screen, "done")
            self.assertEqual(
                [item["code"] for item in bridge.completedQueueResults],
                ["A", "B"],
            )
            sound.assert_called_once_with()

    def test_usage_limit_pauses_queue_and_does_not_start_next_job(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            queue = JobQueue(root / "queue.json")
            first = self._config(root, "A")
            queue.add(first)
            queue.add(self._config(root, "B"))
            bridge = self._bridge(root, queue)
            starts: list[str] = []

            def fake_start(config: JobConfig, **_kwargs: object) -> None:
                starts.append(config.code)
                bridge._active_config = config
                bridge._busy = True

            with (
                patch.object(bridge, "_start_job", side_effect=fake_start),
                patch.object(bridge, "refreshJobs"),
            ):
                bridge.startQueue()
                bridge._finish_operation(
                    "job",
                    None,
                    ProviderError("사용량 한도", kind=ProviderFailureKind.USAGE_LIMIT),
                )

            self.assertEqual(starts, ["A"])
            self.assertFalse(queue.active)
            self.assertEqual(queue.items[0].status, QueueItemStatus.BLOCKED)
            self.assertEqual(queue.items[1].status, QueueItemStatus.WAITING)

    def test_failed_srt_validation_sets_the_job_aside_and_starts_the_next(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            queue = JobQueue(root / "queue.json")
            first = self._config(root, "A")
            queue.add(first)
            queue.add(self._config(root, "B"))
            bridge = self._bridge(root, queue)
            starts: list[str] = []

            def fake_start(config: JobConfig, **_kwargs: object) -> None:
                starts.append(config.code)
                bridge._active_config = config
                bridge._busy = True

            with (
                patch.object(bridge, "_start_job", side_effect=fake_start),
                patch.object(bridge, "_load_results"),
                patch.object(bridge, "refreshJobs"),
                patch("local_subtitle_tool.bridge.QTimer.singleShot") as single_shot,
            ):
                bridge.startQueue()
                bridge._finish_operation("job", (first, _validation(ok=False)), None)

            self.assertEqual(starts, ["A"])
            self.assertTrue(queue.active)
            self.assertIsNone(queue.current)
            self.assertEqual(queue.items[0].status, QueueItemStatus.BLOCKED)
            self.assertEqual(queue.items[1].status, QueueItemStatus.WAITING)
            single_shot.assert_called_once()

    def test_review_keeps_current_item_and_never_advances_queue(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            queue = JobQueue(root / "queue.json")
            first = self._config(root, "A")
            queue.add(first)
            queue.add(self._config(root, "B"))
            bridge = self._bridge(root, queue)

            def fake_start(config: JobConfig, **_kwargs: object) -> None:
                bridge._active_config = config
                bridge._busy = True

            with (
                patch.object(bridge, "_start_job", side_effect=fake_start),
                patch.object(bridge, "refreshJobs"),
                patch.object(bridge, "_open_review"),
            ):
                bridge.startQueue()
                bridge._finish_operation("job", None, TranslationReviewRequired([1]))

            self.assertTrue(queue.active)
            self.assertEqual(queue.current.status, QueueItemStatus.REVIEW)
            self.assertEqual(queue.items[1].status, QueueItemStatus.WAITING)

    def test_finishing_review_restarts_same_item_before_next_item(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            queue = JobQueue(root / "queue.json")
            first = self._config(root, "A")
            item = queue.add(first)
            queue.add(self._config(root, "B"))
            bridge = self._bridge(root, queue)
            queue.start()
            queue.mark_running(item.item_id)
            queue.mark_review(item.item_id, "검토 필요")
            bridge._review_config = first
            bridge._review_items = []

            with patch.object(bridge, "_launch"):
                bridge.finishReview()

            self.assertTrue(bridge.busy)
            self.assertEqual(bridge._active_config, first)
            self.assertEqual(queue.current.status, QueueItemStatus.RUNNING)
            self.assertEqual(queue.items[1].status, QueueItemStatus.WAITING)


if __name__ == "__main__":
    unittest.main()
