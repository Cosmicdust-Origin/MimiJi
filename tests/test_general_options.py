"""General settings: subtitle copy, default output folder, sounds, history clean-up, diagnostics."""

from __future__ import annotations

import os
import tempfile
import unittest
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, QUrl
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from local_subtitle_tool import subtitle_copy
from local_subtitle_tool.bridge import AUTO_CLEAR_DAYS, AppBridge
from local_subtitle_tool.core import JobConfig, JobManifest, JobPaths, JobStatus
from local_subtitle_tool.diagnostics_bundle import build_bundle, redact
from local_subtitle_tool.i18n import translate
from local_subtitle_tool.jobs import JobRegistry
from local_subtitle_tool.qml_gui import create_engine
from local_subtitle_tool.subtitle_copy import (
    MODE_OFF,
    MODE_PLAIN,
    MODE_TAGGED,
    STATUS_COPIED,
    STATUS_ERROR,
    STATUS_FOREIGN,
    STATUS_MISSING,
    STATUS_OFF,
    STATUS_UNCHANGED,
    beside_video_path,
    copy_beside_video,
)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        QQuickStyle.setStyle("Basic")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.settings_path = str(self.root / "settings.ini")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def make_bridge(self) -> AppBridge:
        return AppBridge(
            settings=QSettings(self.settings_path, QSettings.Format.IniFormat),
            registry=JobRegistry(self.root / "registry"),
            auto_diagnose=False,
        )

    def make_config(self, code: str = "WORK", *, finished: bool = True) -> JobConfig:
        video = self.root / "videos" / f"{code} some long title.mp4"
        video.parent.mkdir(parents=True, exist_ok=True)
        video.touch()
        config = JobConfig(video_path=video, code=code, output_dir=self.root / "out" / code)
        config.output_dir.mkdir(parents=True, exist_ok=True)
        if finished:
            JobPaths(config).ko_srt.write_text("1\n00:00:01,000 --> 00:00:02,000\n안녕\n", "utf-8")
        return config


class SubtitleCopyTests(Base):
    def test_target_names(self) -> None:
        config = self.make_config()
        stem = config.video_path.stem
        self.assertEqual(
            beside_video_path(config, MODE_PLAIN), config.video_path.with_name(f"{stem}.srt")
        )
        self.assertEqual(
            beside_video_path(config, MODE_TAGGED), config.video_path.with_name(f"{stem}.ko.srt")
        )
        self.assertIsNone(beside_video_path(config, MODE_OFF))
        self.assertEqual(copy_beside_video(config, MODE_OFF).status, STATUS_OFF)

    def test_copy_then_unchanged_then_refresh_after_a_rerun(self) -> None:
        config = self.make_config()
        target = beside_video_path(config, MODE_PLAIN)
        first = copy_beside_video(config, MODE_PLAIN)
        self.assertEqual((first.status, first.path), (STATUS_COPIED, target))
        self.assertEqual(target.read_bytes(), JobPaths(config).ko_srt.read_bytes())
        self.assertEqual(copy_beside_video(config, MODE_PLAIN).status, STATUS_UNCHANGED)
        # The job runs again and the subtitle changes: our own earlier copy is refreshed.
        JobPaths(config).ko_srt.write_text("1\n00:00:01,000 --> 00:00:02,000\n수정\n", "utf-8")
        self.assertEqual(copy_beside_video(config, MODE_PLAIN).status, STATUS_COPIED)
        self.assertIn("수정", target.read_text("utf-8"))
        self.assertFalse(target.with_name(target.name + ".tmp").exists())

    def test_a_file_we_did_not_write_is_never_replaced(self) -> None:
        config = self.make_config()
        target = beside_video_path(config, MODE_PLAIN)
        target.write_text("someone else's subtitle", "utf-8")
        outcome = copy_beside_video(config, MODE_PLAIN)
        self.assertEqual(outcome.status, STATUS_FOREIGN)
        self.assertEqual(target.read_text("utf-8"), "someone else's subtitle")
        # Not even on a second run, and the tagged name is free.
        self.assertEqual(copy_beside_video(config, MODE_PLAIN).status, STATUS_FOREIGN)
        self.assertEqual(copy_beside_video(config, MODE_TAGGED).status, STATUS_COPIED)

    def test_a_copy_the_user_edited_is_kept(self) -> None:
        config = self.make_config()
        target = beside_video_path(config, MODE_PLAIN)
        copy_beside_video(config, MODE_PLAIN)
        target.write_text("edited by hand", "utf-8")
        JobPaths(config).ko_srt.write_text("new final", "utf-8")
        self.assertEqual(copy_beside_video(config, MODE_PLAIN).status, STATUS_FOREIGN)
        self.assertEqual(target.read_text("utf-8"), "edited by hand")

    def test_missing_source_and_write_errors_are_reported(self) -> None:
        config = self.make_config(finished=False)
        self.assertEqual(copy_beside_video(config, MODE_PLAIN).status, STATUS_MISSING)
        config = self.make_config("OTHER")
        with patch.object(subtitle_copy.os, "replace", side_effect=PermissionError("denied")):
            outcome = copy_beside_video(config, MODE_PLAIN)
        self.assertEqual(outcome.status, STATUS_ERROR)
        self.assertIn("denied", outcome.detail)


class BridgeCopyTests(Base):
    def test_a_finished_job_is_copied_and_announced(self) -> None:
        bridge = self.make_bridge()
        notices: list[str] = []
        bridge.notification.connect(notices.append)
        config = self.make_config()
        bridge._copy_subtitle_beside_video(config)  # off by default
        self.assertEqual(notices, [])
        bridge.copySubtitleMode = MODE_TAGGED
        bridge._copy_subtitle_beside_video(config)
        self.assertEqual(len(notices), 1)
        self.assertIn(".ko.srt", notices[0])
        self.assertTrue(beside_video_path(config, MODE_TAGGED).is_file())
        beside_video_path(config, MODE_PLAIN).write_text("mine", "utf-8")
        bridge.copySubtitleMode = MODE_PLAIN
        bridge._copy_subtitle_beside_video(config)
        self.assertIn("덮어쓰지 않았습니다", notices[-1])

    def test_copy_mode_is_validated_and_saved(self) -> None:
        bridge = self.make_bridge()
        self.assertEqual(bridge.copySubtitleMode, MODE_OFF)
        bridge.copySubtitleMode = "nonsense"
        self.assertEqual(bridge.copySubtitleMode, MODE_OFF)
        bridge.copySubtitleMode = MODE_PLAIN
        self.assertEqual(self.make_bridge().copySubtitleMode, MODE_PLAIN)


class DefaultOutputFolderTests(Base):
    def test_default_folder_is_used_for_the_form_and_for_drops(self) -> None:
        bridge = self.make_bridge()
        video = self.root / "videos" / "ABC-123 title.mp4"
        video.parent.mkdir(parents=True)
        video.touch()
        target = self.root / "all subtitles"
        target.mkdir()
        bridge.defaultOutputDir = str(target)
        self.assertEqual(self.make_bridge().defaultOutputDir, str(target.resolve()))

        bridge._set_video_path(str(video))
        self.assertEqual(Path(bridge.outputDir).parent, target.resolve())
        self.assertEqual(Path(bridge.outputDir).name, bridge.code.replace(" ", " "))

        bridge.enqueueDroppedVideos([QUrl.fromLocalFile(str(video)).toString()])
        queued = bridge._queue.items[0].job_config()
        self.assertEqual(queued.output_dir.parent, target.resolve())

    def test_without_a_default_the_folder_is_beside_the_video(self) -> None:
        bridge = self.make_bridge()
        video = self.root / "videos" / "ABC-123 title.mp4"
        video.parent.mkdir(parents=True)
        video.touch()
        bridge._set_video_path(str(video))
        self.assertEqual(Path(bridge.outputDir).parent, video.parent.resolve())

    def test_a_folder_the_user_chose_on_the_form_still_wins(self) -> None:
        bridge = self.make_bridge()
        bridge.defaultOutputDir = str(self.root)
        chosen = self.root / "picked"
        chosen.mkdir()
        bridge.outputDir = str(chosen)
        video = self.root / "x.mp4"
        video.touch()
        bridge.enqueueDroppedVideos([QUrl.fromLocalFile(str(video)).toString()])
        self.assertEqual(bridge._queue.items[0].job_config().output_dir, chosen)

    def test_a_file_path_is_refused_and_clearing_restores_the_automatic_folder(self) -> None:
        bridge = self.make_bridge()
        notices: list[str] = []
        bridge.notification.connect(notices.append)
        a_file = self.root / "a.txt"
        a_file.write_text("x", "utf-8")
        bridge.defaultOutputDir = str(a_file)
        self.assertEqual(bridge.defaultOutputDir, "")
        self.assertTrue(notices)
        bridge.defaultOutputDir = str(self.root)
        bridge.clearDefaultOutputDir()
        self.assertEqual(bridge.defaultOutputDir, "")
        self.assertEqual(self.make_bridge().defaultOutputDir, "")


class SoundTests(Base):
    def test_sounds_follow_the_settings(self) -> None:
        bridge = self.make_bridge()
        self.assertTrue(bridge.soundDone)
        self.assertFalse(bridge.soundAttention)
        with (
            patch("local_subtitle_tool.bridge._play_completion_sound") as done,
            patch("local_subtitle_tool.bridge._play_attention_sound") as attention,
        ):
            bridge._play_done_sound()
            bridge._play_attention()
            self.assertEqual((done.call_count, attention.call_count), (1, 0))
            bridge.soundDone = False
            bridge.soundAttention = True
            bridge._play_done_sound()
            bridge._play_attention()
            self.assertEqual((done.call_count, attention.call_count), (1, 1))
        restored = self.make_bridge()
        self.assertFalse(restored.soundDone)
        self.assertTrue(restored.soundAttention)

    def test_a_review_request_plays_the_attention_sound(self) -> None:
        from local_subtitle_tool.translator import TranslationReviewRequired

        bridge = self.make_bridge()
        bridge.soundAttention = True
        config = self.make_config()
        bridge._active_config = config
        with (
            patch("local_subtitle_tool.bridge._play_attention_sound") as attention,
            patch.object(bridge, "_open_review"),
        ):
            bridge._finish_operation("job", None, TranslationReviewRequired("확인 필요"))
        attention.assert_called_once_with()


class HistoryCleanupTests(Base):
    def old(self, days: int) -> datetime:
        return datetime.now(UTC) - timedelta(days=days)

    def test_queue_and_job_list_drop_only_old_finished_work(self) -> None:
        bridge = self.make_bridge()
        configs = {name: self.make_config(name) for name in ("OLD", "NEW", "WAIT")}
        for config in configs.values():
            bridge._queue.add(config)
        old_item, new_item, _ = bridge._queue.items
        for item, days in ((old_item, 40), (new_item, 2)):
            bridge._queue.mark_running(item.item_id)
            bridge._queue.mark_completed(item.item_id)
            item.completed_at = self.old(days).isoformat()
        bridge._queue._save()
        for name, days in (("OLD", 40), ("NEW", 2)):
            manifest = JobManifest.load_or_create(configs[name])
            manifest.status = JobStatus.COMPLETED
            manifest.updated_at = self.old(days).isoformat()
            manifest.save()
            bridge._registry.upsert(configs[name])
        unfinished = JobManifest.load_or_create(configs["WAIT"])
        unfinished.status = JobStatus.TRANSLATING
        unfinished.updated_at = self.old(400).isoformat()
        unfinished.save()
        bridge._registry.upsert(configs["WAIT"])

        bridge.autoClearDays = 30
        bridge._auto_clear_history()

        self.assertEqual([i.job_config().code for i in bridge._queue.items], ["NEW", "WAIT"])
        codes = {r.code for r in bridge._registry.list_jobs(include_completed=True, refresh=False)}
        self.assertEqual(codes, {"NEW", "WAIT"})
        # Files are never touched.
        self.assertTrue(JobPaths(configs["OLD"]).ko_srt.is_file())

    def test_off_by_default_and_only_known_values(self) -> None:
        bridge = self.make_bridge()
        self.assertEqual(bridge.autoClearDays, 0)
        bridge.autoClearDays = 5
        self.assertEqual(bridge.autoClearDays, 0)
        for days in AUTO_CLEAR_DAYS:
            bridge.autoClearDays = days
            self.assertEqual(self.make_bridge().autoClearDays, days)
        bridge.autoClearDays = 0
        config = self.make_config("OLD")
        bridge._queue.add(config)
        item = bridge._queue.items[0]
        bridge._queue.mark_running(item.item_id)
        bridge._queue.mark_completed(item.item_id)
        item.completed_at = self.old(900).isoformat()
        bridge._auto_clear_history()
        self.assertEqual(len(bridge._queue.items), 1)


class DiagnosticsBundleTests(Base):
    def test_redaction_covers_every_path_spelling(self) -> None:
        home = Path("C:/Users/someone")
        text = "C:\\Users\\someone\\a c:/users/someone/b C:\\\\Users\\\\someone\\\\c"
        result = redact(text, home)
        self.assertNotIn("someone", result)
        self.assertEqual(result.count("%USERPROFILE%"), 3)

    def test_bundle_contains_redacted_logs_and_report(self) -> None:
        home = self.root / "home" / "someone"
        data_dir, log_dir = self.root / "data", self.root / "logs"
        data_dir.mkdir()
        log_dir.mkdir()
        (log_dir / "app.log").write_text(f"opened {home}\\video.mp4\n", "utf-8")
        (log_dir / "app.log.1").write_text("older\n", "utf-8")
        escaped = str(home).replace("\\", "\\\\")
        (data_dir / "diagnostics.json").write_text(f'{{"path": "{escaped}"}}', "utf-8")
        (data_dir / "queue.json").write_text("not part of the bundle", "utf-8")
        destination = self.root / "out" / "bundle.zip"
        names = build_bundle(destination, data_dir=data_dir, log_dir=log_dir, home=home)
        self.assertEqual(
            sorted(names), ["about.txt", "diagnostics.json", "logs/app.log", "logs/app.log.1"]
        )
        with zipfile.ZipFile(destination) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(names))
            blob = b"".join(archive.read(name) for name in archive.namelist()).decode("utf-8")
        self.assertNotIn("someone", blob)
        self.assertIn("%USERPROFILE%", blob)

    def test_bridge_export_writes_the_chosen_file(self) -> None:
        bridge = self.make_bridge()
        notices: list[str] = []
        bridge.notification.connect(notices.append)
        destination = self.root / "diag.zip"
        with (
            patch(
                "local_subtitle_tool.bridge.QFileDialog.getSaveFileName",
                return_value=(str(destination), ""),
            ),
            patch("local_subtitle_tool.bridge.app_data_dir", return_value=self.root),
            patch("local_subtitle_tool.bridge.log_directory", return_value=self.root),
        ):
            bridge.exportDiagnostics()
        self.assertTrue(zipfile.is_zipfile(destination))
        self.assertIn("진단 정보 파일", notices[-1])
        with patch(
            "local_subtitle_tool.bridge.QFileDialog.getSaveFileName", return_value=("", "")
        ):
            before = len(notices)
            bridge.exportDiagnostics()
        self.assertEqual(len(notices), before)


class GeneralPageControlsTests(Base):
    def find_item(self, window, object_name: str):
        pending = [window.contentItem()]
        while pending:
            item = pending.pop()
            if item.objectName() == object_name:
                return item
            pending.extend(item.childItems())
        return None

    def test_the_choices_drive_the_bridge(self) -> None:
        bridge = self.make_bridge()
        engine = create_engine(bridge)
        window = engine.rootObjects()[0]
        window.show()
        bridge.showScreen("general")
        for _ in range(20):
            self.app.processEvents()
            QTest.qWait(5)
        cases = [
            ("copySubtitleChoice", 2, lambda: bridge.copySubtitleMode == MODE_TAGGED),
            ("soundDoneChoice", 1, lambda: bridge.soundDone is False),
            ("soundAttentionChoice", 1, lambda: bridge.soundAttention is True),
            ("autoClearChoice", 2, lambda: bridge.autoClearDays == 30),
        ]
        for name, index, check in cases:
            box = self.find_item(window, name)
            self.assertIsNotNone(box, name)
            box.setProperty("currentIndex", index)
            box.activated.emit(index)
            self.assertTrue(check(), name)
        window.close()
        engine.deleteLater()

    def test_japanese_texts_exist(self) -> None:
        for text in (
            "영상 옆에 자막 복사",
            "기본 출력 폴더",
            "완료 알림음",
            "끝난 작업 자동 정리",
            "진단 정보 내보내기",
            "영상 옆에 자막을 복사했습니다: a.srt",
            "영상 옆에 같은 이름의 파일이 이미 있어 덮어쓰지 않았습니다: a.srt",
            "진단 정보 파일 4개를 내보냈습니다: x.zip",
        ):
            self.assertFalse(any("가" <= ch <= "힣" for ch in translate(text, "ja")), text)


if __name__ == "__main__":
    unittest.main()
