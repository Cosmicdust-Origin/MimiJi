from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from local_subtitle_tool.core import JobConfig, JobManifest, JobPaths
from local_subtitle_tool.queue import (
    MAX_QUEUE_ITEMS,
    JobQueue,
    QueueItemStatus,
    QueueStoreError,
)


class JobQueueTests(unittest.TestCase):
    def _config(self, root: Path, code: str, **changes: object) -> JobConfig:
        video = root / f"{code}.mp4"
        video.touch(exist_ok=True)
        values: dict[str, object] = {
            "video_path": video,
            "code": code,
            "output_dir": root / "output",
        }
        values.update(changes)
        return JobConfig(**values)  # type: ignore[arg-type]

    def test_maximum_ten_and_duplicate_outputs_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            queue = JobQueue(root / "queue.json")
            for index in range(MAX_QUEUE_ITEMS):
                queue.add(self._config(root, f"CODE-{index:03d}"))
            self.assertEqual(len(queue.items), MAX_QUEUE_ITEMS)
            with self.assertRaisesRegex(QueueStoreError, "최대 10개"):
                queue.add(self._config(root, "CODE-999"))

            smaller = JobQueue(root / "other.json")
            smaller.add(self._config(root, "SAME"))
            with self.assertRaisesRegex(QueueStoreError, "같은 영상"):
                smaller.add(self._config(root, "SAME"))
            different_video = root / "different.mp4"
            different_video.touch()
            with self.assertRaisesRegex(QueueStoreError, "같은 출력 폴더"):
                smaller.add(
                    JobConfig(
                        video_path=different_video,
                        code="SAME",
                        output_dir=root / "output",
                    )
                )

    def test_config_is_snapshotted_and_each_job_has_a_separate_state_dir(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            queue = JobQueue(root / "queue.json")
            first = self._config(root, "A", model="gpt-5.6-luna")
            second = self._config(root, "B", model="gpt-6-luna")
            queue.add(first)
            queue.add(second)

            self.assertEqual(queue.items[0].job_config().model, "gpt-5.6-luna")
            self.assertEqual(queue.items[1].job_config().model, "gpt-6-luna")
            self.assertNotEqual(JobPaths(first).state_dir, JobPaths(second).state_dir)

            first_manifest = JobManifest.load_or_create(first)
            first_manifest.translation_sessions["active"] = {"session_id": "first-only"}
            first_manifest.save()
            second_manifest = JobManifest.load_or_create(second)

            self.assertEqual(
                JobManifest.load_or_create(first).translation_sessions["active"][
                    "session_id"
                ],
                "first-only",
            )
            self.assertIsNone(second_manifest.translation_sessions["active"])

    def test_completed_jobs_free_slots_and_remain_saved(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "queue.json"
            queue = JobQueue(path)
            for index in range(MAX_QUEUE_ITEMS):
                queue.add(self._config(root, f"OLD-{index:03d}"))
            completed = queue.items[:-1]
            for item in completed:
                queue.mark_completed(item.item_id)

            for index in range(MAX_QUEUE_ITEMS - 1):
                queue.add(self._config(root, f"NEW-{index:03d}"))
            restored = JobQueue(path)
            self.assertEqual(restored.pending_count, MAX_QUEUE_ITEMS)
            self.assertEqual(
                [
                    item.item_id
                    for item in restored.items
                    if item.status == QueueItemStatus.COMPLETED
                ],
                [item.item_id for item in completed],
            )
            with self.assertRaisesRegex(QueueStoreError, "최대 10개"):
                restored.add(self._config(root, "TOO-MANY"))

    def test_order_and_state_are_persisted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "queue.json"
            queue = JobQueue(path)
            first = queue.add(self._config(root, "A"))
            second = queue.add(self._config(root, "B"))
            queue.move(second.item_id, -1)
            queue.start()
            queue.mark_running(second.item_id)

            restored = JobQueue(path)
            self.assertTrue(restored.active)
            self.assertEqual(restored.current_item_id, second.item_id)
            self.assertEqual(restored.items[0].item_id, second.item_id)
            self.assertEqual(restored.current.status, QueueItemStatus.RUNNING)
            self.assertNotEqual(first.item_id, second.item_id)

    def test_drag_reorder_moves_only_waiting_items_and_keeps_current_slot(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "queue.json"
            queue = JobQueue(path)
            current = queue.add(self._config(root, "CURRENT"))
            first = queue.add(self._config(root, "FIRST"))
            second = queue.add(self._config(root, "SECOND"))
            third = queue.add(self._config(root, "THIRD"))
            queue.start()
            queue.mark_running(current.item_id)

            queue.move_to(third.item_id, 0)

            self.assertEqual(
                [item.item_id for item in queue.items],
                [current.item_id, third.item_id, first.item_id, second.item_id],
            )
            restored = JobQueue(path)
            self.assertEqual(restored.items[0].item_id, current.item_id)
            with self.assertRaisesRegex(QueueStoreError, "대기 중인 작업만"):
                restored.move_to(current.item_id, 2)

    def test_app_restart_pauses_and_requeues_interrupted_item(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "queue.json"
            queue = JobQueue(path)
            item = queue.add(self._config(root, "A"))
            queue.start()
            queue.mark_running(item.item_id)

            restored = JobQueue(path)
            self.assertTrue(restored.recover_interrupted())
            self.assertFalse(restored.active)
            self.assertIsNone(restored.current_item_id)
            self.assertEqual(restored.items[0].status, QueueItemStatus.WAITING)

    def test_blocked_item_must_be_explicitly_retried_or_removed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            queue = JobQueue(root / "queue.json")
            item = queue.add(self._config(root, "A"))
            queue.start()
            queue.mark_running(item.item_id)
            queue.mark_blocked(item.item_id, "로그인 필요")

            self.assertFalse(queue.active)
            self.assertEqual(queue.current.status, QueueItemStatus.BLOCKED)
            queue.retry_blocked()
            self.assertIsNone(queue.current)
            self.assertEqual(queue.items[0].status, QueueItemStatus.WAITING)


if __name__ == "__main__":
    unittest.main()
