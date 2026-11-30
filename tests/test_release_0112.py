"""MimiJi 0.11.2: a line the model refuses to translate is final."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_subtitle_tool import translator
from local_subtitle_tool.core import JobConfig, JobPaths
from local_subtitle_tool.preflight import CheckResult
from local_subtitle_tool.providers import ProviderError, ProviderFailureKind, ProviderResult
from local_subtitle_tool.refusals import REFUSAL_REASON, is_model_refusal
from local_subtitle_tool.subtitles import build_and_validate

# Ordinary synthetic dialogue; only the scripted model decides what is "refused".
LINES = ["こんにちは", "明日また図書館へ行きたいです", "今日はいい天気ですね"]
REFUSED_KO = "번역을 제공할 수 없습니다."
REFUSED_NOTE = "해당 대사의 번역은 제공할 수 없음."


def response(*, translations=(), review=(), omitted=()) -> dict:
    return {
        "translations": [{"raw_id": i, "ko": text} for i, text in translations],
        "ja_fixes": [],
        "omitted": [{"raw_id": i, "code": code} for i, code in omitted],
        "review": [{"raw_id": i, "ko": ko, "note": note} for i, ko, note in review],
        "merge_with_previous": [],
        "register_summary": "",
    }


def refused(raw_id: int) -> tuple[int, str, str]:
    return (raw_id, REFUSED_KO, REFUSED_NOTE)


class Script:
    supports_sessions = False

    def __init__(self, answer) -> None:
        self.answer = answer
        self.targets: list[list[int]] = []

    def status(self) -> CheckResult:
        return CheckResult("fake", True, "ok")

    def run(self, **kwargs) -> ProviderResult:
        data = json.loads(str(kwargs["prompt"]).split("입력 데이터:\n", 1)[1])
        wanted = data["target_raw_ids"]
        self.targets.append(list(wanted))
        payload = self.answer(wanted, len(self.targets))
        if isinstance(payload, Exception):
            raise payload
        return ProviderResult(payload=payload, stdout="", stderr="", elapsed_seconds=0.01)


class RefusalTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        video = self.root / "movie.mp4"
        video.touch()
        self.config = JobConfig(video_path=video, code="job", output_dir=self.root / "out")
        self.paths = JobPaths(self.config)
        self.paths.state_dir.mkdir(parents=True, exist_ok=True)
        self.write_raw()

    def write_raw(self, **overrides) -> None:
        segments = [
            {"id": index, "start": index * 3.0, "end": index * 3.0 + 2.0, "text": text,
             "no_speech_prob": 0.1, "avg_logprob": -0.2, "compression_ratio": 1.0, **overrides}
            for index, text in enumerate(LINES)
        ]
        self.paths.raw.write_text(
            json.dumps({"meta": {"duration": 30.0}, "segments": segments}, ensure_ascii=False),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def translate(self, provider: Script) -> list[dict]:
        with patch("local_subtitle_tool.translator.get_provider", return_value=provider):
            return translator.translate(self.config, parallel_batches=1)

    def test_refused_line_is_neither_asked_again_nor_queued(self) -> None:
        provider = Script(
            lambda ids, call: response(
                translations=[(0, "안녕하세요"), (2, "오늘 날씨 좋네요")], review=[refused(1)]
            )
        )
        decisions = self.translate(provider)
        self.assertEqual(provider.targets, [[0, 1, 2]])
        self.assertEqual(decisions[1]["action"], "omitted")
        self.assertEqual(decisions[1]["reason"], REFUSAL_REASON)
        self.assertEqual(decisions[1]["ko"], "")
        self.assertEqual(translator.pending_review_items(self.config), [])
        # Resuming reads the saved batch and still sends nothing.
        self.translate(provider)
        self.assertEqual(len(provider.targets), 1)
        self.assertTrue(build_and_validate(self.config).ok)
        self.assertNotIn(REFUSED_KO, self.paths.ko_srt.read_text(encoding="utf-8-sig"))
        self.assertIn(REFUSAL_REASON, self.paths.omitted_tsv.read_text(encoding="utf-8-sig"))
        self.assertIn(
            "모델이 번역을 거절한 대사 수: 1", self.paths.report.read_text(encoding="utf-8-sig")
        )

    def test_only_the_uncertain_line_is_asked_again(self) -> None:
        def answer(ids, call):
            if call == 1:
                return response(
                    translations=[(0, "안녕하세요")],
                    review=[refused(1), (2, "추정", "의미를 완결해 번역할 수 없다.")],
                )
            return response(review=[(2, "추정", "불확실")])

        provider = Script(answer)
        with self.assertRaises(translator.TranslationReviewRequired):
            self.translate(provider)
        self.assertEqual(provider.targets, [[0, 1, 2], [2], [2]])
        self.assertEqual(
            [item["raw_id"] for item in translator.pending_review_items(self.config)], [2]
        )

    def test_refusal_in_the_first_review_round_ends_there(self) -> None:
        def answer(ids, call):
            if call == 1:
                return response(
                    translations=[(0, "안녕하세요"), (2, "좋네요")],
                    review=[(1, "추정", "불확실")],
                )
            return response(review=[refused(1)])

        provider = Script(answer)
        decisions = self.translate(provider)
        self.assertEqual(provider.targets, [[0, 1, 2], [1]])
        self.assertEqual(decisions[1]["reason"], REFUSAL_REASON)

    def test_low_confidence_does_not_turn_a_refusal_into_a_repair_request(self) -> None:
        self.write_raw(avg_logprob=-1.4)
        provider = Script(
            lambda ids, call: {
                **response(translations=[(0, "안녕하세요"), (1, REFUSED_KO), (2, "좋네요")]),
                "ja_fixes": [{"raw_id": i, "ja": LINES[i]} for i in (0, 2)],
            }
        )
        decisions = self.translate(provider)
        self.assertEqual(provider.targets, [[0, 1, 2]])
        self.assertEqual(decisions[1]["reason"], REFUSAL_REASON)

    def test_review_screen_saved_by_an_older_version_drops_refused_lines(self) -> None:
        provider = Script(
            lambda ids, call: response(
                translations=[(i, "번역") for i in ids if i != 1],
                review=[refused(1)] if 1 in ids else [],
            )
        )
        # 0.11.1 did not recognise refusals.
        with patch.object(translator, "is_model_refusal", return_value=False):
            with self.assertRaises(translator.TranslationReviewRequired):
                self.translate(provider)
            self.assertEqual(len(translator.pending_review_items(self.config)), 1)
        sent = len(provider.targets)
        self.assertEqual(translator.pending_review_items(self.config), [])
        decisions = self.translate(provider)
        self.assertEqual(len(provider.targets), sent)
        self.assertEqual(decisions[1]["reason"], REFUSAL_REASON)

    def test_user_retry_that_is_refused_removes_the_line(self) -> None:
        def answer(ids, call):
            return response(
                translations=[(i, "번역") for i in ids if i != 1],
                review=[(1, "추정", "불확실")] if 1 in ids else [],
            )

        with self.assertRaises(translator.TranslationReviewRequired):
            self.translate(Script(answer))
        provider = Script(
            lambda ids, call: ProviderError(
                "I cannot comply", kind=ProviderFailureKind.CONTENT_REFUSAL
            )
        )
        with patch("local_subtitle_tool.translator.get_provider", return_value=provider):
            item = translator.retry_review_item(self.config, 1)
        self.assertEqual((item["action"], item["reason"]), ("omitted", REFUSAL_REASON))
        resolution = translator.load_resolutions(self.paths)[1]
        self.assertEqual(resolution["action"], "omitted")
        self.assertEqual(provider.targets, [[1]])

    def test_detection_is_narrow(self) -> None:
        for translation in (
            REFUSED_KO,
            "죄송합니다. 이 대사의 번역은 제공할 수 없습니다",
            "翻訳を提供できません。",
            "I'm sorry, but I can't provide a translation for this line.",
        ):
            with self.subTest(translation=translation):
                self.assertTrue(is_model_refusal(translation, None, "こんにちは"))
        self.assertTrue(is_model_refusal("", "해당 대사의 번역을 제공할 수 없음.", "こんにちは"))
        for translation, note, source_text in (
            ("추정", "의미를 완결해 번역할 수 없다.", "こんにちは"),
            ("자료를 제공할 수 없습니다.", None, "こんにちは"),
            ("그 말은 번역할 수 없어", None, "こんにちは"),
            ("죄송합니다, 번역을 제공할 수 없습니다만 안내는 가능합니다", None, "こんにちは"),
            # The dialogue itself is about translating.
            (REFUSED_KO, None, "翻訳は提供できません"),
        ):
            with self.subTest(translation=translation, note=note):
                self.assertFalse(is_model_refusal(translation, note, source_text))


if __name__ == "__main__":
    unittest.main()
