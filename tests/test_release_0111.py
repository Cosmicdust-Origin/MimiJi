"""MimiJi 0.11.1: a refused omission must not fail a one-line review re-request."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_subtitle_tool import translator
from local_subtitle_tool.core import JobConfig, JobPaths
from local_subtitle_tool.i18n import translate as translate_ui
from local_subtitle_tool.preflight import CheckResult
from local_subtitle_tool.providers import ProviderResult

# A synthetic line: ordinary words with weak silence evidence, which a model may judge
# to be a hallucination while the omission check does not allow dropping it.
SUSPECT_LINE = "明日また図書館へ行きたいです"


def response(*, translations=(), review=(), omitted=()) -> dict:
    return {
        "translations": [{"raw_id": i, "ko": text} for i, text in translations],
        "ja_fixes": [],
        "omitted": [{"raw_id": i, "code": code} for i, code in omitted],
        "review": [{"raw_id": i, "ko": text, "note": "불확실"} for i, text in review],
        "merge_with_previous": [],
        "register_summary": "",
    }


class Script:
    """Batch: both lines need review. Every later request omits line 1."""

    supports_sessions = False

    def __init__(self, code: str = "hallucination") -> None:
        self.code = code
        self.targets: list[list[int]] = []

    def status(self) -> CheckResult:
        return CheckResult("fake", True, "ok")

    def run(self, **kwargs) -> ProviderResult:
        data = json.loads(str(kwargs["prompt"]).split("입력 데이터:\n", 1)[1])
        wanted = data["target_raw_ids"]
        self.targets.append(list(wanted))
        if len(self.targets) == 1:
            payload = response(review=[(0, "첫 줄 추정"), (1, "둘째 줄 추정")])
        elif len(wanted) > 1:
            # Round 1: still unsure about both lines.
            payload = response(review=[(0, "첫 줄 추정"), (1, "둘째 줄 추정")])
        elif wanted == [0]:
            payload = response(translations=[(0, "첫 줄")])
        else:
            payload = response(omitted=[(1, self.code)])
        return ProviderResult(payload=payload, stdout="", stderr="", elapsed_seconds=0.01)


class RefusedOmissionTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        video = self.root / "movie.mp4"
        video.touch()
        self.config = JobConfig(video_path=video, code="job", output_dir=self.root / "out")
        paths = JobPaths(self.config)
        paths.state_dir.mkdir(parents=True, exist_ok=True)
        segments = [
            {"id": index, "start": index * 3.0, "end": index * 3.0 + 2.0, "text": text,
             "no_speech_prob": 0.3, "avg_logprob": -0.2, "compression_ratio": 1.0}
            for index, text in enumerate(["こんにちは", SUSPECT_LINE])
        ]
        paths.raw.write_text(
            json.dumps({"meta": {"duration": 30.0}, "segments": segments}, ensure_ascii=False),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_job(self, provider: Script) -> list[str]:
        log: list[str] = []
        with patch("local_subtitle_tool.translator.get_provider", return_value=provider):
            with self.assertRaises(translator.TranslationReviewRequired):
                translator.translate(self.config, parallel_batches=1, progress=log.append)
        return log

    def test_single_line_is_asked_once_and_stays_in_review(self) -> None:
        for code in ("hallucination", "endcard", "moan", "breath"):
            with self.subTest(code=code):
                self.tearDown()
                self.setUp()
                provider = Script(code)
                log = self.run_job(provider)
                self.assertEqual(provider.targets.count([1]), 1, provider.targets)
                self.assertFalse([line for line in log if "INVALID_OUTPUT" in line], log)
                item = translator.pending_review_items(self.config)[0]
                self.assertEqual(item["raw_id"], 1)
                self.assertEqual(item["reason"], translator.UNCONFIRMED_OMISSION_REASON)
                # The tentative translation of the earlier round is not lost.
                self.assertEqual(item["ko"], "둘째 줄 추정")
                records = [
                    json.loads(path.read_text("utf-8"))
                    for path in JobPaths(self.config).batches_dir.glob("review_single_*.json")
                    if not path.name.endswith("_provider_output.json")
                ]
                self.assertFalse([record for record in records if record.get("failed")])

    def test_resuming_reuses_the_review_result(self) -> None:
        provider = Script()
        self.run_job(provider)
        sent = len(provider.targets)
        self.run_job(provider)
        self.assertEqual(len(provider.targets), sent)

    def test_user_retry_reports_review_instead_of_an_error(self) -> None:
        provider = Script()
        self.run_job(provider)
        sent = len(provider.targets)
        with patch("local_subtitle_tool.translator.get_provider", return_value=provider):
            item = translator.retry_review_item(self.config, 1)
        self.assertEqual(item["action"], "review")
        self.assertEqual(item["reason"], translator.UNCONFIRMED_OMISSION_REASON)
        self.assertEqual(len(provider.targets), sent + 1)
        # Nothing was decided for the user.
        self.assertNotIn(1, translator.load_resolutions(JobPaths(self.config)))

    def test_other_requests_still_reject_the_omission(self) -> None:
        segments = {1: {"id": 1, "text": SUSPECT_LINE, "no_speech_prob": 0.3}}
        token = translator._ACTIVE_RUN.set(
            translator._RunContext(sessions=None, phase=None, segments_by_id=segments)
        )
        try:
            valid, problems = translator._partition_items(
                response(omitted=[(1, "hallucination")]), [1]
            )
            self.assertEqual(valid, {})
            self.assertTrue(any("생략할 수 없습니다" in text for text in problems))
            unknown, _ = translator._partition_items(
                response(omitted=[(1, "not-a-code")]), [1], refused_omission_as_review=True
            )
            self.assertEqual(unknown, {})
        finally:
            translator._ACTIVE_RUN.reset(token)

    def test_rescue_line_with_this_reason_is_not_auto_accepted(self) -> None:
        confident = {"rescue": True, "text": SUSPECT_LINE, "no_speech_prob": 0.1,
                     "avg_logprob": -0.2, "compression_ratio": 1.0}
        self.assertFalse(
            translator._safe_for_automatic_review_accept(
                confident, translator.UNCONFIRMED_OMISSION_REASON
            )
        )

    def test_reason_has_a_japanese_translation(self) -> None:
        text = translate_ui(translator.UNCONFIRMED_OMISSION_REASON, "ja")
        self.assertNotRegex(text, "[가-힣]")


if __name__ == "__main__":
    unittest.main()
