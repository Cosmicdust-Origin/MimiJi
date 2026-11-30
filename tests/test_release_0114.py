"""MimiJi 0.11.4: the folder of an earlier job is not carried over to other videos."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, QUrl
from PySide6.QtWidgets import QApplication

from local_subtitle_tool.bridge import AppBridge
from local_subtitle_tool.core import JobConfig
from local_subtitle_tool.jobs import JobRegistry


class CarriedOverOutputFolderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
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
        self.old_folder = self.root / "earlier"
        # What opening, resuming or reviewing an earlier job leaves on the form.
        self.bridge._load_config(
            JobConfig(
                video_path=self.video("earlier.mp4"),
                code="earlier",
                output_dir=self.old_folder,
            )
        )
        self.bridge.showScreen("home")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def video(self, name: str) -> Path:
        path = self.root / name
        path.touch()
        return path

    def drop(self, *names: str) -> list[Path]:
        before = len(self.bridge._queue.items)
        urls = [QUrl.fromLocalFile(str(self.video(name))).toString() for name in names]
        self.bridge.enqueueDroppedVideos(urls)
        return [item.job_config().output_dir for item in self.bridge._queue.items[before:]]

    def test_loaded_job_keeps_its_own_folder(self) -> None:
        # Resuming must still write where the job was writing.
        self.assertEqual(Path(self.bridge.outputDir), self.old_folder)
        self.assertEqual(self.bridge.buildConfig().output_dir, self.old_folder)

    def test_dropped_videos_get_their_own_folders(self) -> None:
        self.assertEqual(self.drop("one.mp4", "two.mp4"), [self.root / "one", self.root / "two"])

    def test_newly_chosen_video_gets_its_own_folder(self) -> None:
        self.bridge.videoPath = str(self.video("fresh.mp4"))
        self.assertEqual(Path(self.bridge.outputDir), self.root / "fresh")

    def test_folder_the_user_picks_afterwards_is_shared(self) -> None:
        shared = self.root / "shared"
        self.bridge.outputDir = str(shared)
        self.assertEqual(self.drop("one.mp4", "two.mp4"), [shared, shared])
        self.bridge.videoPath = str(self.video("fresh.mp4"))
        self.assertEqual(Path(self.bridge.outputDir), shared)

    def test_picking_the_loaded_folder_again_counts_as_a_choice(self) -> None:
        self.bridge.outputDir = str(self.old_folder)
        self.assertEqual(self.drop("one.mp4"), [self.old_folder])

    def test_clearing_the_field_returns_to_separate_folders(self) -> None:
        self.bridge.outputDir = str(self.root / "shared")
        self.bridge.outputDir = ""
        self.assertEqual(self.drop("one.mp4"), [self.root / "one"])

    def test_new_job_forgets_the_choice(self) -> None:
        self.bridge.outputDir = str(self.root / "shared")
        self.bridge.newJob()
        self.assertEqual(self.drop("one.mp4"), [self.root / "one"])


if __name__ == "__main__":
    unittest.main()
