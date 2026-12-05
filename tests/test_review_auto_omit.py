"""Review screen: after a minute of silence it settles itself, unless strict review is on."""

from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QObject, QSettings
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication

from local_subtitle_tool.bridge import (
    REVIEW_AUTO_ACCEPT_SECONDS,
    REVIEW_AUTO_FINISH_SECONDS,
    AppBridge,
)
from local_subtitle_tool.core import JobConfig
from local_subtitle_tool.i18n import translate
from local_subtitle_tool.jobs import JobRegistry
from local_subtitle_tool.qml_gui import create_engine
from local_subtitle_tool.translator import AUTO_OMIT_REASON

SAFE = {"raw_id": 1, "kind": "review", "ko": "안전", "resolved": False, "auto_accept_safe": True}
RISKY = {"raw_id": 2, "kind": "review", "ko": "위험", "resolved": False, "auto_accept_safe": False}
NO_KO = {"raw_id": 3, "kind": "review", "ko": "", "resolved": False, "auto_accept_safe": True}
HELD = {"raw_id": 4, "kind": "held", "ko": "", "resolved": False, "auto_accept_safe": False}


class ReviewAutoOmitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        QQuickStyle.setStyle("Basic")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.settings_path = str(self.root / "settings.ini")
        self.bridge = self.make_bridge()
        video = self.root / "REVIEW.mp4"
        video.touch()
        self.config = JobConfig(video_path=video, code="REVIEW", output_dir=self.root / "out")
        self.bridge._review_config = self.config
        self.bridge._screen = "review"
        self.notices: list[str] = []
        self.bridge.notification.connect(self.notices.append)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def make_bridge(self) -> AppBridge:
        return AppBridge(
            settings=QSettings(self.settings_path, QSettings.Format.IniFormat),
            registry=JobRegistry(self.root / "registry"),
            auto_diagnose=False,
        )

    def silence(self, seconds: int = REVIEW_AUTO_ACCEPT_SECONDS) -> None:
        self.bridge._review_last_activity = time.monotonic() - seconds - 1

    def resolve_all(self, *_args: object, **_kwargs: object) -> None:
        self.bridge._review_items = []
        self.bridge._arm_review_idle_timer()

    def test_strict_review_is_off_by_default_and_persists(self) -> None:
        self.assertFalse(self.bridge.strictReview)
        self.bridge.strictReview = True
        self.assertTrue(self.make_bridge().strictReview)
        self.bridge.strictReview = False
        self.assertFalse(self.make_bridge().strictReview)

    def test_reset_settings_turns_strict_review_off(self) -> None:
        self.bridge.strictReview = True
        self.bridge.resetSettings()
        self.assertFalse(self.bridge.strictReview)

    def test_default_arms_the_countdown_even_when_nothing_is_safe(self) -> None:
        for items in ([RISKY], [NO_KO], [HELD], [RISKY, NO_KO, HELD]):
            self.bridge._review_items = [dict(item) for item in items]
            self.bridge.noteReviewActivity()
            self.assertTrue(self.bridge.reviewAutoAcceptActive, items)
            self.assertEqual(self.bridge.reviewAutoAcceptSeconds, REVIEW_AUTO_ACCEPT_SECONDS)

    def test_strict_review_does_not_arm_without_a_safe_row(self) -> None:
        self.bridge.strictReview = True
        for items in ([RISKY], [NO_KO], [HELD], [RISKY, HELD]):
            self.bridge._review_items = [dict(item) for item in items]
            self.bridge.noteReviewActivity()
            self.assertFalse(self.bridge.reviewAutoAcceptActive, items)

    def test_silence_accepts_safe_rows_and_omits_the_rest(self) -> None:
        self.bridge._review_items = [dict(i) for i in (SAFE, RISKY, NO_KO, HELD)]
        self.bridge.noteReviewActivity()
        self.silence()
        with (
            patch(
                "local_subtitle_tool.bridge.accept_model_translations", return_value=(1, [])
            ) as accept,
            patch("local_subtitle_tool.bridge.omit_review_items", return_value=3) as omit,
            patch.object(self.bridge, "loadReviewItems", side_effect=self.resolve_all),
        ):
            # The first reload (after accepting) still lists the other three rows.
            reloads = iter(
                [
                    lambda: setattr(
                        self.bridge, "_review_items", [dict(i) for i in (RISKY, NO_KO, HELD)]
                    ),
                    self.resolve_all,
                ]
            )
            self.bridge.loadReviewItems.side_effect = lambda: next(reloads)()
            self.bridge._tick()

        accept.assert_called_once_with(self.config, raw_ids=[1])
        omit.assert_called_once_with(self.config, [2, 3, 4], reason=AUTO_OMIT_REASON)
        # Nothing is left, so the second minute (auto start) is counting down.
        self.assertTrue(self.bridge.reviewAutoFinishActive)
        self.assertEqual(self.bridge.reviewAutoFinishSeconds, REVIEW_AUTO_FINISH_SECONDS)
        self.assertEqual(1, len(self.notices))
        self.assertIn("1개를 채택하고 3개를 자막에서 삭제했습니다", self.notices[0])
        self.assertIn("1줄은 번역 배치가 보류된 줄입니다", self.notices[0])

    def test_silence_omits_when_there_is_nothing_to_accept(self) -> None:
        self.bridge._review_items = [dict(RISKY), dict(HELD)]
        self.bridge.noteReviewActivity()
        self.silence()
        with (
            patch("local_subtitle_tool.bridge.accept_model_translations") as accept,
            patch("local_subtitle_tool.bridge.omit_review_items", return_value=2) as omit,
            patch.object(self.bridge, "loadReviewItems", side_effect=self.resolve_all),
        ):
            self.bridge._tick()
        accept.assert_not_called()
        omit.assert_called_once_with(self.config, [2, 4], reason=AUTO_OMIT_REASON)
        self.assertTrue(self.bridge.reviewAutoFinishActive)
        self.assertIn("확인이 필요한 2개를 자막에서 삭제했습니다", self.notices[0])

    def test_strict_review_never_omits(self) -> None:
        self.bridge.strictReview = True
        self.bridge._review_items = [dict(SAFE), dict(RISKY), dict(HELD)]
        self.bridge.noteReviewActivity()
        self.silence()
        with (
            patch(
                "local_subtitle_tool.bridge.accept_model_translations", return_value=(1, [])
            ) as accept,
            patch("local_subtitle_tool.bridge.omit_review_items") as omit,
            patch.object(
                self.bridge,
                "loadReviewItems",
                side_effect=lambda: setattr(
                    self.bridge, "_review_items", [dict(RISKY), dict(HELD)]
                ),
            ),
        ):
            self.bridge._tick()
        accept.assert_called_once_with(self.config, raw_ids=[1])
        omit.assert_not_called()
        self.assertFalse(self.bridge.reviewAutoAcceptActive)
        self.assertFalse(self.bridge.reviewAutoFinishActive)

    def test_activity_keeps_resetting_the_countdown(self) -> None:
        self.bridge._review_items = [dict(RISKY)]
        self.bridge.noteReviewActivity()
        self.silence(REVIEW_AUTO_ACCEPT_SECONDS - 5)
        before = self.bridge._review_last_activity
        self.bridge.noteReviewActivity()  # a click, an edit or a scroll
        self.assertGreater(self.bridge._review_last_activity, before)
        with patch("local_subtitle_tool.bridge.omit_review_items") as omit:
            self.bridge._tick()
        omit.assert_not_called()

    def test_the_review_page_counts_what_the_rule_will_drop(self) -> None:
        self.bridge._review_items = [dict(i) for i in (SAFE, RISKY, NO_KO, HELD)]
        self.assertEqual(self.bridge.reviewAutoDeleteCount, 3)
        self.bridge.strictReview = True
        self.assertEqual(self.bridge.reviewAutoDeleteCount, 0)

    def test_omission_is_recorded_with_its_own_reason(self) -> None:
        from local_subtitle_tool import translator

        raw = [{"id": 7, "start": 1.0, "end": 2.0, "text": "ん"}]
        stored: list[dict] = []
        with (
            patch.object(translator, "_load_raw_segments", return_value=raw),
            patch.object(
                translator, "_store_resolutions", side_effect=lambda _c, e: stored.extend(e)
            ),
        ):
            translator.omit_review_items(self.config, [7], reason=AUTO_OMIT_REASON)
            translator.omit_review_items(self.config, [7])
        self.assertEqual(stored[0]["reason"], AUTO_OMIT_REASON)
        self.assertEqual(stored[1]["reason"], "검토 화면에서 자막에서 제외")
        self.assertTrue(all(item["action"] == "omitted" for item in stored))

    def test_japanese_messages(self) -> None:
        held = (
            " 이 중 1줄은 번역 배치가 보류된 줄입니다. "
            "직접 확인하려면 설정에서 엄밀 검토를 켜십시오."
        )
        cases = [
            "1분 동안 입력이 없어 모델 번역 2개를 채택하고 3개를 자막에서 삭제했습니다.",
            "1분 동안 입력이 없어 모델 번역 2개를 채택하고 3개를 자막에서 삭제했습니다." + held,
            "1분 동안 입력이 없어 확인이 필요한 3개를 자막에서 삭제했습니다.",
            "1분 동안 입력이 없어 확인이 필요한 3개를 자막에서 삭제했습니다." + held,
            held,
            AUTO_OMIT_REASON,
        ]
        for text in cases:
            result = translate(text, "ja")
            self.assertNotEqual(result, text)
            self.assertFalse(any("가" <= ch <= "힣" for ch in result), result)


class StrictReviewSettingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        QQuickStyle.setStyle("Basic")
        cls.app = QApplication.instance() or QApplication([])

    def test_the_settings_page_choice_drives_the_bridge(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bridge = AppBridge(
                settings=QSettings(str(root / "s.ini"), QSettings.Format.IniFormat),
                registry=JobRegistry(root / "registry"),
                auto_diagnose=False,
            )
            engine = create_engine(bridge)
            window = engine.rootObjects()[0]
            window.show()
            bridge.showScreen("settings")
            for _ in range(20):
                self.app.processEvents()
            box = window.findChild(QObject, "strictReviewChoice")
            self.assertIsNotNone(box)
            self.assertEqual(box.property("currentIndex"), 0)  # off by default
            box.setProperty("currentIndex", 1)
            box.activated.emit(1)
            self.assertTrue(bridge.strictReview)
            window.close()
            engine.deleteLater()


if __name__ == "__main__":
    unittest.main()
