"""MimiJi 0.10.1: rescue hallucination guards and safe review timeout."""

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
from local_subtitle_tool.policy import (
    rescue_hallucination_reason,
    should_drop_segment,
)
from local_subtitle_tool.transcriber import _rescue_reject_reason
from local_subtitle_tool.translator import (
    _auto_omit,
    _safe_for_automatic_review_accept,
)


def _segment(text: str, **changes: object) -> dict[str, object]:
    segment: dict[str, object] = {
        "id": 1,
        "start": 100.0,
        "end": 101.0,
        "text": text,
        "rescue": True,
        "no_speech_prob": 0.1,
        "avg_logprob": -0.2,
        "compression_ratio": 1.0,
        "words": [],
    }
    segment.update(changes)
    return segment


class RescueHallucinationPolicyTests(unittest.TestCase):
    def test_japanese_outro_and_combined_outro_are_rejected_only_for_rescue(self) -> None:
        outro = _segment("次の動画でお会いしましょう")
        conversational_outro = _segment("最後まで見てくれてありがとう!")
        korean_outro = _segment("끝까지 봐주셔서 감사합니다.")
        combined = _segment(
            "最後までご視聴いただきありがとうございます。次の動画でお会いしましょう!"
        )

        self.assertEqual(rescue_hallucination_reason(outro), "generic_phrase")
        self.assertEqual(
            rescue_hallucination_reason(conversational_outro), "generic_phrase"
        )
        self.assertEqual(rescue_hallucination_reason(korean_outro), "generic_phrase")
        self.assertEqual(rescue_hallucination_reason(combined), "generic_phrase")
        self.assertTrue(should_drop_segment(outro))
        self.assertTrue(should_drop_segment(conversational_outro))
        self.assertTrue(_auto_omit(outro))

        genuine_outro = {**outro, "rescue": False, "no_speech_prob": 0.05, "end": 12.0}
        genuine_conversational_outro = {
            **conversational_outro,
            "rescue": False,
            "no_speech_prob": 0.05,
            "end": 12.0,
        }
        self.assertFalse(should_drop_segment(genuine_outro))
        self.assertFalse(should_drop_segment(genuine_conversational_outro))

    def test_long_clause_loop_is_rejected_but_short_emphasis_is_preserved(self) -> None:
        loop = _segment(
            "顔にスタッフさんが来たら、顔にスタッフさんが来たら、"
            "顔にスタッフさんが来たら、"
        )
        short_emphasis = _segment("ダメ、ダメ、ダメ")

        self.assertEqual(rescue_hallucination_reason(loop), "repetition")
        self.assertEqual(_rescue_reject_reason(loop, []), "repetition")
        self.assertIsNone(rescue_hallucination_reason(short_emphasis))
        self.assertIsNone(_rescue_reject_reason(short_emphasis, []))

    def test_degenerate_word_timing_rejects_unrelated_rescue_sentence(self) -> None:
        segment = _segment(
            "スタッフさんがこちらに来ます",
            start=200.0,
            end=220.0,
            words=[
                {"start": 200.0, "end": 219.0, "word": "スタッフ", "probability": 0.9}
            ],
        )

        self.assertEqual(rescue_hallucination_reason(segment), "word_timing")
        self.assertEqual(_rescue_reject_reason(segment, []), "word_timing")

    def test_questionable_rescue_review_is_not_safe_for_timeout_acceptance(self) -> None:
        confident = _segment("もう少しゆっくり", rescue=True)
        low_confidence = _segment("嫌だ", rescue=True, avg_logprob=-0.9)

        self.assertTrue(_safe_for_automatic_review_accept(confident, "뜻을 확인함"))
        self.assertFalse(_safe_for_automatic_review_accept(low_confidence, "가능한 번역"))
        self.assertFalse(
            _safe_for_automatic_review_accept(
                confident, "실제 발화인지 음성 인식 반복인지 확정하기 어렵다"
            )
        )
        self.assertTrue(
            _safe_for_automatic_review_accept(
                {**low_confidence, "rescue": False}, "가능한 번역"
            )
        )


class RescueReviewBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        QQuickStyle.setStyle("Basic")
        cls.app = QApplication.instance() or QApplication([])

    def _bridge(self, root: Path) -> AppBridge:
        return AppBridge(
            settings=QSettings(str(root / "settings.ini"), QSettings.Format.IniFormat),
            registry=JobRegistry(root / "registry"),
            auto_diagnose=False,
        )

    def test_timeout_accepts_only_rows_marked_safe(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            video = root / "REVIEW.mp4"
            video.touch()
            config = JobConfig(video_path=video, code="REVIEW", output_dir=root / "output")
            bridge = self._bridge(root)
            bridge.strictReview = True  # the default also drops the risky row
            bridge._review_config = config
            bridge._screen = "review"
            bridge._review_items = [
                {
                    "raw_id": 1,
                    "kind": "review",
                    "ko": "안전한 번역",
                    "resolved": False,
                    "auto_accept_safe": True,
                },
                {
                    "raw_id": 2,
                    "kind": "review",
                    "ko": "의심스러운 번역",
                    "resolved": False,
                    "auto_accept_safe": False,
                },
            ]

            with (
                patch(
                    "local_subtitle_tool.bridge.accept_model_translations",
                    return_value=(1, []),
                ) as accept,
                patch.object(bridge, "loadReviewItems"),
            ):
                bridge._auto_accept_review_items()

            accept.assert_called_once_with(config, raw_ids=[1])
            self.assertEqual(bridge.reviewUnsafeAutoAcceptCount, 1)

    def test_timeout_does_not_arm_when_only_risky_rows_remain(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bridge = self._bridge(root)
            bridge.strictReview = True  # strict review keeps risky rows for a person
            video = root / "REVIEW.mp4"
            video.touch()
            bridge._review_config = JobConfig(
                video_path=video, code="REVIEW", output_dir=root / "output"
            )
            bridge._screen = "review"
            bridge._review_items = [
                {
                    "raw_id": 2,
                    "kind": "review",
                    "ko": "의심스러운 번역",
                    "resolved": False,
                    "auto_accept_safe": False,
                }
            ]

            bridge._arm_review_idle_timer()

            self.assertFalse(bridge.reviewAutoAcceptActive)


if __name__ == "__main__":
    unittest.main()
