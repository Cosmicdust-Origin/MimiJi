"""MimiJi 0.11.2: videos dropped on the new-job page go straight to the queue."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QMimeData, QPoint, QPointF, QSettings, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication

from local_subtitle_tool.bridge import AppBridge
from local_subtitle_tool.i18n import translate as translate_ui
from local_subtitle_tool.jobs import JobRegistry
from local_subtitle_tool.qml_gui import create_engine


class DropToQueueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        QQuickStyle.setStyle("Basic")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        settings = QSettings(str(self.root / "settings.ini"), QSettings.Format.IniFormat)
        self.bridge = AppBridge(
            settings=settings,
            registry=JobRegistry(self.root / "registry"),
            auto_diagnose=False,
        )
        self.messages: list[str] = []
        self.bridge.notification.connect(self.messages.append)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def videos(self, *names: str) -> list[str]:
        urls = []
        for name in names:
            path = self.root / name
            path.touch()
            urls.append(QUrl.fromLocalFile(str(path)).toString())
        return urls

    def queued(self) -> list:
        return [item.job_config() for item in self.bridge._queue.items]

    def test_drop_order_becomes_queue_order_with_the_form_settings(self) -> None:
        self.bridge.formSourceLanguage = "en"
        self.bridge.formTargetLanguage = "ko"
        self.bridge.termHints = "도서관"
        self.bridge.enqueueDroppedVideos(self.videos("cherry.mp4", "apple.mkv", "banana.mov"))
        configs = self.queued()
        self.assertEqual(
            [config.video_path.name for config in configs],
            ["cherry.mp4", "apple.mkv", "banana.mov"],
        )
        self.assertEqual({config.language_pair for config in configs}, {"en-ko"})
        self.assertEqual({config.term_hints for config in configs}, {"도서관"})
        self.assertEqual([config.code for config in configs], ["cherry", "apple", "banana"])
        self.assertEqual(
            [config.output_dir for config in configs],
            [self.root / "cherry", self.root / "apple", self.root / "banana"],
        )
        # The form keeps its settings and does not take over a dropped file.
        self.assertEqual((self.bridge.videoPath, self.bridge.termHints), ("", "도서관"))
        self.assertIn("영상 3개를 순서대로", self.messages[-1])
        # Dropping again appends.
        self.bridge.enqueueDroppedVideos(self.videos("date.avi"))
        self.assertEqual(self.queued()[-1].video_path.name, "date.avi")

    def test_unusable_files_are_reported_and_the_rest_are_queued(self) -> None:
        first, second = self.videos("one.mp4", "two.mp4")
        subtitle = self.videos("note.srt")[0]
        self.bridge.enqueueDroppedVideos([first, subtitle, first, second])
        self.assertEqual([c.video_path.name for c in self.queued()], ["one.mp4", "two.mp4"])
        message = self.messages[-1]
        self.assertIn("2개를 큐에 추가하고 2개는 넣지 못했습니다", message)
        self.assertIn("note.srt: 영상 파일이 아닙니다.", message)
        self.assertNotRegex(
            translate_ui(message, "ja"), "[가-힣]", translate_ui(message, "ja")
        )

    def test_queue_limit_keeps_the_first_files(self) -> None:
        names = [f"clip{index:02d}.mp4" for index in range(22)]
        self.bridge.enqueueDroppedVideos(self.videos(*names))
        self.assertEqual([c.video_path.name for c in self.queued()], names[:20])
        message = self.messages[-1]
        self.assertIn("20개를 큐에 추가하고 2개는 넣지 못했습니다", message)
        self.assertEqual(message.splitlines()[1:], ["큐 한도(20개)로 2개를 추가하지 못했습니다."])
        self.assertNotRegex(translate_ui(message, "ja"), "[가-힣]")

    def test_files_that_infer_the_same_title_stay_separate(self) -> None:
        self.bridge.enqueueDroppedVideos(self.videos("ABC-123-cd1.mp4", "ABC-123-cd2.mp4"))
        first, second = self.queued()
        self.assertEqual(first.code, "ABC-123")
        self.assertEqual(second.code, "ABC-123-cd2")
        self.assertNotEqual(first.output_dir, second.output_dir)

    def test_full_history_does_not_block_form_or_multifile_selection(self) -> None:
        queue = self.bridge._queue
        old_names = [f"old{index}.mp4" for index in range(10)]
        self.bridge.enqueueDroppedVideos(self.videos(*old_names))
        for item in queue.items[:-1]:
            queue.mark_completed(item.item_id)
        self.assertTrue(self.bridge.queueCanAdd)

        one = QUrl(self.videos("single.mp4")[0]).toLocalFile()
        picker = "local_subtitle_tool.bridge.QFileDialog.getOpenFileNames"
        with patch(picker, return_value=([one], "")):
            self.bridge.chooseVideo()
        self.assertEqual(Path(self.bridge.videoPath), Path(one))
        self.bridge.enqueueJob()
        selected_names = ["third.mp4", "first.mp4", "second.mp4"]
        many = [QUrl(url).toLocalFile() for url in self.videos(*selected_names)]
        with patch(picker, return_value=(many, "")):
            self.bridge.chooseVideo()
        self.assertEqual(
            [config.video_path.name for config in self.queued()],
            [*old_names, "single.mp4", *selected_names],
        )
        self.assertEqual(self.bridge.queuePendingCount, 5)
        self.assertIn("현재 5/20개입니다.", self.messages[-1])
        dropped = ["last.mp4", "next.mp4", "final.mp4"]
        self.bridge.enqueueDroppedVideos(self.videos(*dropped))
        self.assertEqual([config.video_path.name for config in self.queued()][-3:], dropped)
        self.assertIn("현재 8/20개입니다.", self.messages[-1])

    def test_a_chosen_output_folder_is_used_for_every_file(self) -> None:
        self.bridge.outputDir = str(self.root / "all")
        self.bridge.enqueueDroppedVideos(self.videos("one.mp4", "two.mp4"))
        self.assertEqual({c.output_dir for c in self.queued()}, {self.root / "all"})

    def test_a_real_drop_on_the_window_reaches_the_queue_in_order(self) -> None:
        engine = create_engine(self.bridge)
        window = engine.rootObjects()[0]
        try:
            self.bridge._screen = "home"
            self.bridge.stateChanged.emit()
            window.show()
            for _ in range(20):
                self.app.processEvents()
            mime = QMimeData()
            mime.setUrls([QUrl(url) for url in self.videos("second.mp4", "first.mp4")])
            # On the settings column, away from the dashed drop box.
            position = QPoint(int(window.width()) - 200, 200)
            arguments = (Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier)
            self.app.sendEvent(window, QDragEnterEvent(position, *arguments))
            self.app.sendEvent(window, QDragMoveEvent(position, *arguments))
            self.app.sendEvent(window, QDropEvent(QPointF(position), *arguments))
            self.app.processEvents()
            self.assertEqual(
                [c.video_path.name for c in self.queued()], ["second.mp4", "first.mp4"]
            )
        finally:
            window.close()
            engine.deleteLater()
            self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
