"""Review auto-settling, skipping bad queue items and preparing videos during a job."""

from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QObject, QPoint, QPointF, QSettings, Qt, qInstallMessageHandler
from PySide6.QtQuick import QQuickItem
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from local_subtitle_tool.bridge import (
    MAX_QUEUE_FAILURES_IN_A_ROW,
    REVIEW_AUTO_ACCEPT_SECONDS,
    AppBridge,
    UserActionRequired,
)
from local_subtitle_tool.core import JobConfig
from local_subtitle_tool.i18n import translate
from local_subtitle_tool.jobs import JobRegistry
from local_subtitle_tool.providers import ProviderError, ProviderFailureKind
from local_subtitle_tool.qml_gui import create_engine
from local_subtitle_tool.queue import JobQueue, QueueItemStatus
from local_subtitle_tool.subtitles import ValidationResult
from local_subtitle_tool.translator import TranslationCancelled, TranslationReviewRequired


def validation(ok: bool = True) -> ValidationResult:
    return ValidationResult(
        ok=ok, ja_cues=1, ko_cues=1, timing_mismatches=0, overlaps=0, reversals=0,
        japanese_residue=0, forbidden_markers=0, junk_fragments=0,
        goodnight_false_positives=0, duration_overruns=0,
    )


def review_row(raw_id: int, ko: str = "번역", **extra: object) -> dict:
    return {
        "raw_id": raw_id, "kind": "review", "start": raw_id, "end": raw_id + 1,
        "raw_ja": "原文", "speaker": None, "ja_fixed": "原文", "ko": ko, "reason": "",
        "held_kind": "", "resolved": False, "resolution_source": None,
        "resolution_label": "", "auto_accept_safe": True, **extra,
    }


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        QQuickStyle.setStyle("Basic")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.queue = JobQueue(self.root / "queue.json")
        self.bridge = AppBridge(
            settings=QSettings(str(self.root / "s.ini"), QSettings.Format.IniFormat),
            registry=JobRegistry(self.root / "registry"),
            queue=self.queue,
            auto_diagnose=False,
        )
        self.notices: list[str] = []
        self.bridge.notification.connect(self.notices.append)

    def config(self, code: str) -> JobConfig:
        video = self.root / f"{code}.mp4"
        video.touch()
        return JobConfig(video_path=video, code=code, output_dir=self.root / code)


class QueueFlowTests(Base):
    """The worker is replaced: ``_launch`` only records that a job was started."""

    def setUp(self) -> None:
        super().setUp()
        for target in (
            patch.object(self.bridge, "_launch"),
            patch.object(self.bridge, "_load_results"),
            patch.object(self.bridge, "_play_done_sound"),
            patch(
                "local_subtitle_tool.bridge.QTimer.singleShot",
                side_effect=lambda _delay, callback: callback(),
            ),
        ):
            target.start()
            self.addCleanup(target.stop)

    def add(self, *codes: str) -> None:
        for code in codes:
            self.queue.add(self.config(code))

    def end(self, error: BaseException | None = None, *, ok: bool = True) -> None:
        config = self.bridge._active_config
        result = None if error is not None else (config, validation(ok))
        self.bridge._finish_operation("job", result, error)

    def states(self) -> dict[str, str]:
        return {item.job_config().code: str(item.status) for item in self.queue.items}

    def test_a_failed_video_is_skipped_and_the_rest_runs(self) -> None:
        self.add("A", "B", "C")
        self.bridge.startQueue()
        self.end(ok=False)
        self.assertEqual(self.bridge.jobCode, "B")
        self.end(RuntimeError("손상된 영상"))
        self.assertEqual(self.bridge.jobCode, "C")
        self.end()
        self.assertEqual(self.states(), {"A": "blocked", "B": "blocked", "C": "completed"})
        self.assertFalse(self.queue.active)
        self.assertIn("2개는 확인이 필요합니다", self.notices[-1])
        self.assertEqual([r["code"] for r in self.bridge.completedQueueResults], ["C"])

    def test_shared_problems_stop_the_queue(self) -> None:
        for error in (
            ProviderError("한도", kind=ProviderFailureKind.USAGE_LIMIT),
            ProviderError("로그인", kind=ProviderFailureKind.AUTH_REQUIRED),
            UserActionRequired("CUDA"),
            TranslationCancelled("중지"),
        ):
            with self.subTest(error=error):
                self.queue.items.clear()
                self.queue.current_item_id = None
                self.add("A", "B")
                self.bridge.startQueue()
                self.end(error)
                self.assertEqual(self.states(), {"A": "blocked", "B": "waiting"})
                self.assertFalse(self.queue.active)
                self.assertFalse(self.bridge.busy)

    def test_a_missing_video_does_not_stop_the_queue(self) -> None:
        self.add("A", "B")
        self.bridge.startQueue()
        (self.root / "A.mp4").unlink()
        self.end(UserActionRequired("영상을 찾을 수 없습니다."))
        self.assertEqual(self.bridge.jobCode, "B")
        self.assertTrue(self.bridge.busy)

    def test_failures_in_a_row_pause_the_queue(self) -> None:
        self.add(*"ABCDE")
        self.bridge.startQueue()
        for _ in range(MAX_QUEUE_FAILURES_IN_A_ROW):
            self.end(RuntimeError("오류"))
        self.assertFalse(self.bridge.busy)
        self.assertFalse(self.queue.active)
        self.assertEqual(self.queue.waiting_count, 2)
        self.assertIn("연달아 실패", self.bridge.queuePausedReason)

    def test_skip_goes_on_and_retry_runs_the_item_next(self) -> None:
        self.add("A", "B", "C")
        self.bridge.startQueue()
        self.end(ProviderError("한도", kind=ProviderFailureKind.USAGE_LIMIT))
        first = self.queue.items[0].item_id
        self.bridge.skipQueueItem(first)
        self.assertEqual(self.bridge.jobCode, "B")
        self.assertEqual(self.states()["A"], "blocked")
        self.bridge.retryQueueItem(first)  # while B runs: next, ahead of C
        self.end()
        self.assertEqual(self.bridge.jobCode, "A")
        self.end()
        self.end()
        self.assertEqual(set(self.states().values()), {"completed"})

    def test_start_with_only_blocked_items_tries_them_again(self) -> None:
        self.add("A")
        self.bridge.startQueue()
        self.end(RuntimeError("오류"))
        self.assertFalse(self.queue.active)
        self.assertTrue(self.bridge.queueCanStart)
        self.bridge.startQueue()
        self.assertTrue(self.bridge.busy)
        self.assertEqual(self.states(), {"A": "running"})

    def test_a_blocked_item_finished_from_the_history_is_completed(self) -> None:
        self.add("A", "B")
        self.bridge.startQueue()
        self.end(RuntimeError("오류"))
        self.end()
        self.bridge._start_job(self.queue.items[0].job_config(), resume=True)
        self.end()
        self.assertEqual(set(self.states().values()), {"completed"})

    def test_the_form_survives_the_queue_moving_on(self) -> None:
        self.add("A", "B")
        self.bridge.startQueue()
        self.bridge.showScreen("home")
        self.assertEqual(self.bridge.screen, "home")
        self.config("NEXT")
        self.bridge.videoPath = str(self.root / "NEXT.mp4")
        self.bridge.termHints = "이름"
        self.end()
        self.assertEqual(self.bridge.jobCode, "B")
        self.assertEqual(self.bridge.screen, "home")
        self.assertEqual((self.bridge.code, self.bridge.termHints), ("NEXT", "이름"))
        self.assertFalse(self.bridge.canStart)
        self.assertTrue(self.bridge.canEnqueue)
        self.bridge.enqueueJob()
        self.end()
        self.assertEqual(self.bridge.jobCode, "NEXT")  # added while the queue ran
        self.end()
        self.assertEqual(len(self.bridge.completedQueueResults), 3)

    def test_the_queue_can_follow_a_job_started_on_its_own(self) -> None:
        self.config("SOLO")
        self.bridge.videoPath = str(self.root / "SOLO.mp4")
        self.bridge.startJob()
        self.assertEqual((self.bridge.jobCode, self.bridge.videoPath), ("SOLO", ""))
        self.add("A")
        self.assertTrue(self.bridge.queueCanStart)
        self.bridge.startQueue()
        self.assertEqual(self.bridge.jobCode, "SOLO")
        self.end()
        self.assertEqual(self.bridge.jobCode, "A")

    def test_a_job_that_never_began_gives_its_form_back(self) -> None:
        self.config("SOLO")
        self.bridge.videoPath = str(self.root / "SOLO.mp4")
        self.bridge.startJob()
        self.end(UserActionRequired("CUDA"))
        self.assertEqual(self.bridge.screen, "diagnostic")
        self.assertEqual(self.bridge.code, "SOLO")

    def test_review_keeps_the_queue_waiting_for_a_person(self) -> None:
        self.add("A", "B")
        self.bridge.startQueue()
        self.end(TranslationReviewRequired([1]))
        self.assertEqual(self.states(), {"A": "review", "B": "waiting"})
        self.assertEqual(self.bridge.screen, "review")

    def test_history_is_only_read_while_a_job_runs(self) -> None:
        self.add("A")
        self.bridge.startQueue()
        with patch.object(self.bridge._registry, "list_jobs", return_value=[]) as listing:
            self.bridge.showScreen("jobs")
        self.assertEqual(self.bridge.screen, "jobs")
        self.assertFalse(listing.call_args.kwargs["refresh"])


class ReviewAutoTests(Base):
    def setUp(self) -> None:
        super().setUp()
        self.bridge._review_config = self.config("R")
        self.bridge._screen = "review"
        self.bridge._review_items = [review_row(1), review_row(2, "", kind="held")]
        self.bridge._arm_review_idle_timer()

    def test_nothing_is_decided_once_someone_reviews(self) -> None:
        self.assertTrue(self.bridge.reviewAutoAcceptActive)
        self.bridge.noteReviewActivity()
        self.assertFalse(self.bridge.reviewAutoAcceptActive)
        self.assertTrue(self.bridge.reviewAutoPaused)
        with (
            patch("local_subtitle_tool.bridge.omit_review_items") as omit,
            patch("local_subtitle_tool.bridge.accept_model_translations") as accept,
            patch("local_subtitle_tool.bridge.time.monotonic",
                  return_value=time.monotonic() + REVIEW_AUTO_ACCEPT_SECONDS * 10),
        ):
            self.bridge._tick()
        omit.assert_not_called()
        accept.assert_not_called()
        self.bridge.resumeReviewAuto()
        self.assertTrue(self.bridge.reviewAutoAcceptActive)

    def test_stop_also_stops_the_automatic_build(self) -> None:
        self.bridge._review_items = []
        self.bridge._arm_review_idle_timer()
        self.assertTrue(self.bridge.reviewAutoFinishActive)
        self.bridge.pauseReviewAuto()
        self.bridge.noteReviewActivity()
        self.assertFalse(self.bridge.reviewAutoFinishActive)

    def test_an_autosaved_edit_counts_but_never_builds_by_itself(self) -> None:
        self.bridge._review_items = [review_row(1)]
        rebuilt: list[int] = []
        self.bridge.reviewChanged.connect(lambda: rebuilt.append(1))
        with patch(
            "local_subtitle_tool.bridge.save_manual_translation",
            return_value={"ko": "고침", "ja_fixed": "原文"},
        ) as save:
            self.assertFalse(self.bridge.autosaveReviewEdit(1, "", "  "))
            self.assertTrue(self.bridge.autosaveReviewEdit(1, "", "고침"))
        save.assert_called_once()
        self.assertEqual(self.bridge.reviewUnresolvedCount, 0)
        self.assertFalse(self.bridge.reviewAutoFinishActive)
        self.assertEqual((rebuilt, self.notices), ([], []))

    def test_an_edit_that_cannot_be_saved_yet_is_silent(self) -> None:
        with patch(
            "local_subtitle_tool.bridge.save_manual_translation", side_effect=ValueError("残り")
        ):
            self.assertFalse(self.bridge.autosaveReviewEdit(1, "", "残り"))
        self.assertEqual(self.notices, [])
        self.assertEqual(self.bridge.reviewUnresolvedCount, 2)

    def test_the_next_review_counts_down_again(self) -> None:
        self.bridge.noteReviewActivity()
        rows = [review_row(5)]
        with patch("local_subtitle_tool.bridge.pending_review_items", return_value=rows):
            self.bridge._open_review(self.config("S"))
        self.assertTrue(self.bridge.reviewAutoAcceptActive)


class ScreenTests(Base):
    def setUp(self) -> None:
        super().setUp()
        self.messages: list[str] = []
        previous = qInstallMessageHandler(lambda _t, _c, text: self.messages.append(text))
        self.addCleanup(qInstallMessageHandler, previous)
        self.engine = create_engine(self.bridge)
        self.window = self.engine.rootObjects()[0]
        self.window.resize(900, 620)
        self.window.show()
        self.addCleanup(self.engine.deleteLater)
        self.addCleanup(self.window.close)

    def settle(self, rounds: int = 15) -> None:
        for _ in range(rounds):
            self.app.processEvents()
            time.sleep(0.005)

    def items(self, root: QQuickItem | None = None) -> list[QQuickItem]:
        found: list[QQuickItem] = []
        stack = [root or self.window.contentItem()]
        while stack:
            item = stack.pop()
            if item.isVisible():
                found.append(item)
                stack.extend(item.childItems())
        return found

    def item(self, name: str) -> QQuickItem:
        return next(i for i in self.items() if i.objectName() == name)

    def click(self, item: QQuickItem) -> None:
        centre = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
        QTest.mouseClick(
            self.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
            QPoint(centre.x(), centre.y()),
        )
        self.settle()

    def open_review(self, count: int = 3) -> None:
        self.bridge._review_config = self.config("R")
        self.bridge._review_items = [review_row(i) for i in range(1, count + 1)]
        self.bridge.reviewChanged.emit()
        self.bridge.showScreen("review")
        self.settle()

    def test_nothing_is_wider_than_the_smallest_window(self) -> None:
        self.bridge.enqueueDroppedVideos([])
        self.config("긴 이름의 샘플 영상")
        self.bridge.videoPath = str(self.root / "긴 이름의 샘플 영상.mp4")
        for language in ("ko", "ja"):
            self.bridge.uiLanguage = language
            self.bridge._review_config = self.config("R")
            self.bridge._review_items = [review_row(1), review_row(2, "", kind="held")]
            self.bridge.reviewChanged.emit()
            for screen in ("home", "queue", "jobs", "settings", "general", "review"):
                self.bridge.showScreen(screen)
                self.settle()
                for item in self.items():
                    if item.metaObject().className().startswith("QQuickText"):
                        left = item.mapToScene(QPointF(0, 0)).x()
                        right = left + min(item.width(), item.property("contentWidth") or 0)
                        where = (language, screen, item.property("text"))
                        self.assertLessEqual(right, self.window.width() - 20, where)
        # Qt reports a loop inside its own Dialog when the language changes.
        ours = [m for m in self.messages if ".qml" in m and "QML Dialog" not in m]
        self.assertEqual([], ours)

    def test_opening_the_review_keeps_the_countdown_and_a_click_holds_it(self) -> None:
        self.open_review(12)
        self.assertTrue(self.bridge.reviewAutoAcceptActive)
        self.bridge.reviewChanged.emit()  # a rebuilt list is not a person
        self.settle()
        self.assertTrue(self.bridge.reviewAutoAcceptActive)
        self.click(self.item("reviewAutoToggle"))
        self.assertTrue(self.bridge.reviewAutoPaused)
        self.click(self.item("reviewAutoToggle"))
        self.assertTrue(self.bridge.reviewAutoAcceptActive)

    def test_typing_is_saved_without_losing_the_cursor(self) -> None:
        self.window.resize(1240, 900)
        self.window.requestActivate()
        self.open_review()
        # The first row; the last one can lie under the edge of the list.
        field = min(
            (
                i for i in self.items()
                if i.inherits("QQuickTextField") and i.property("text") == "번역"
            ),
            key=lambda i: i.mapToScene(QPointF(0, 0)).y(),
        )
        self.assertTrue(QTest.qWaitForWindowActive(self.window))
        self.click(field)
        self.assertTrue(field.hasActiveFocus())
        with patch(
            "local_subtitle_tool.bridge.save_manual_translation",
            return_value={"ko": "번역 new", "ja_fixed": "原文"},
        ) as save:
            QTest.keyClick(self.window, Qt.Key.Key_End)
            for key in "new":
                QTest.keyClick(self.window, key)
            deadline = time.monotonic() + 5
            while not save.called and time.monotonic() < deadline:
                self.settle(5)
        self.assertEqual(save.call_args.args[1:], (1, "原文", "번역new"))
        self.assertTrue(field.hasActiveFocus())
        self.assertEqual(self.bridge.reviewUnresolvedCount, 2)

    def test_blocked_item_offers_skip_retry_and_remove(self) -> None:
        for code in ("A", "B"):
            self.queue.add(self.config(code))
        first = self.queue.items[0].item_id
        self.queue.mark_running(first)
        self.queue.mark_blocked(first, "오류")
        self.bridge.queueChanged.emit()
        self.bridge.showScreen("queue")
        self.settle()
        self.assertIsNotNone(self.item("queueSkip"))
        self.assertIsNotNone(self.item("queueRetry"))
        self.click(self.item("queueRemoveBlocked"))
        self.assertEqual(len(self.queue.items), 1)
        self.assertEqual(self.queue.items[0].status, QueueItemStatus.WAITING)

    def test_a_video_can_be_queued_while_a_job_runs(self) -> None:
        self.bridge._busy = True
        self.bridge.showScreen("home")
        self.config("NEXT")
        self.bridge.videoPath = str(self.root / "NEXT.mp4")
        self.bridge.stateChanged.emit()
        self.settle()
        self.click(self.item("enqueueButton"))
        self.assertEqual([i.job_config().code for i in self.queue.items], ["NEXT"])
        self.assertTrue(self.window.findChild(QObject, "videoDropArea").property("enabled"))


class JapaneseTests(unittest.TestCase):
    def test_new_messages_have_no_korean_left(self) -> None:
        for text in (
            "작업 큐를 마쳤습니다. 2개는 확인이 필요합니다.",
            "작업 3개가 연달아 실패해 작업 큐를 일시정지했습니다.",
            "A 작업을 건너뛰고 다음 작업을 시작합니다: SRT 자동 검증을 통과하지 못했습니다.",
            "막힌 작업을 다음 차례로 옮겼습니다.",
            "막힌 작업만 다시 시도할 수 있습니다.",
            "지금 작업이 끝나면 작업 큐를 이어서 진행합니다.",
            "앞선 작업이 멈춰 작업 큐를 시작하지 않았습니다.",
        ):
            shown = translate(text, "ja")
            self.assertFalse(any("가" <= ch <= "힣" for ch in shown), shown)


if __name__ == "__main__":
    unittest.main()
