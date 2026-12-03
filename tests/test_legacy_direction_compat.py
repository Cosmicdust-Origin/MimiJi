"""ja-ko and ko-ja must behave exactly as in MimiJi 0.10.1.

The digests below were captured from the 0.10.1 sources before English support was
added. A change here means existing jobs would be transcribed or translated again (the
prompt, schema and policy are part of the cache fingerprints), or their files would
move. Update a digest only for a deliberate change to these two directions.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from local_subtitle_tool import jobs, policy, subtitles, transcriber, translator
from local_subtitle_tool.core import JobConfig, JobPaths

PAIRS = ("ja-ko", "ko-ja")

SEGMENTS = [
    {"id": 0, "start": 0.0, "end": 1.5, "text": "あの、行きましょう", "no_speech_prob": 0.05,
     "avg_logprob": -0.2, "compression_ratio": 1.1, "speaker": "SPEAKER_00"},
    {"id": 1, "start": 1.6, "end": 3.0, "text": "그러니까 말이야", "no_speech_prob": 0.5,
     "avg_logprob": -0.9, "compression_ratio": 1.2, "speaker": "SPEAKER_00"},
    # Latin vocal sounds stay "words" for these directions, as in 0.10.1.
    {"id": 2, "start": 3.2, "end": 4.0, "text": "Mm.", "no_speech_prob": 0.1,
     "avg_logprob": -0.8, "compression_ratio": 0.9},
    {"id": 3, "start": 4.1, "end": 6.0, "text": "ありがとうございました", "no_speech_prob": 0.6,
     "avg_logprob": -0.3, "compression_ratio": 1.0, "rescue": True},
    {"id": 4, "start": 6.2, "end": 7.0, "text": "Thank you.", "no_speech_prob": 0.7,
     "avg_logprob": -0.3, "compression_ratio": 1.0},
]
DECISIONS = [
    {"raw_id": 0, "action": "translated", "ja_fixed": "あの、行きましょう", "ko": "저기, 가요.",
     "merge_with_previous": False},
    {"raw_id": 1, "action": "translated", "ja_fixed": "그러니까 말이야",
     "ko": "그러니까 그게 말이죠, 생각보다 훨씬 긴 문장이라서 두 줄로 나뉘어야 합니다.",
     "merge_with_previous": True},
    {"raw_id": 2, "action": "omitted", "ja_fixed": "Mm.", "ko": "", "merge_with_previous": False},
]


def _digest(value: object) -> str:
    text = value if isinstance(value, str) else json.dumps(
        value, ensure_ascii=False, sort_keys=True, default=str
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _config(root: Path, pair: str) -> JobConfig:
    return JobConfig(
        video_path=root / "movie.mkv",
        code="Title",
        output_dir=root / "out",
        language_pair=pair,
    )


def snapshot(root: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for pair in PAIRS:
        config = _config(root, pair)
        common = {"code": "Title", "all_segments": SEGMENTS, "context_size": 2,
                  "direction": pair}
        prompt = translator._make_prompt(target_ids=[1, 2], **common)
        result[f"{pair}.prompt"] = _digest(prompt)
        result[f"{pair}.prompt_full"] = _digest(
            translator._make_prompt(
                target_ids=[0, 1],
                terms=["역모", "中宮"],
                register_summary="두 사람은 반말을 쓴다.",
                previous_review={1: {"ja_fixed": "a", "ko": "b", "reason": "c"}},
                **common,
            )
        )
        result[f"{pair}.repair"] = _digest(
            translator._make_repair_prompt(target_ids=[1], problems=["p1"], **common)
        )
        result[f"{pair}.schema"] = _digest(translator._schema_for(pair))
        result[f"{pair}.batch_fingerprint"] = _digest(
            translator._batch_fingerprint(config, prompt=prompt, target_ids=[1, 2])
        )
        result[f"{pair}.review_fingerprint"] = _digest(
            translator._batch_fingerprint(
                config, prompt=prompt, target_ids=[1, 2], stage="review_small"
            )
        )
        groups = subtitles.group_translated_decisions(SEGMENTS, DECISIONS, language_pair=pair)
        result[f"{pair}.groups"] = _digest(groups)
        cues = subtitles._build_cues(SEGMENTS, DECISIONS, language_pair=pair)
        result[f"{pair}.srt"] = _digest(
            subtitles._render_srt(cues, "ja") + subtitles._render_srt(cues, "ko")
        )
        result[f"{pair}.polish_prompt"] = _digest(
            translator._merge_polish_prompt(config, groups, register_summary="r")
        )
        result[f"{pair}.verify_prompt"] = _digest(translator._merge_verify_prompt(config, groups))
        result[f"{pair}.transcription"] = _digest(
            transcriber._settings_fingerprint(language=config.direction.source)
        )
        result[f"{pair}.transcription_terms"] = _digest(
            transcriber._settings_fingerprint(language=config.direction.source, hotwords="a, b")
        )
        paths = JobPaths(config)
        result[f"{pair}.files"] = _digest([path.name for path in paths.final_outputs])
        result[f"{pair}.config_keys"] = _digest(sorted(config.to_dict()))
        compact = {
            "translations": [{"raw_id": 0, "ko": "안녕", "ja": "こんにちは"}],
            "ja_fixes": [],
            "ko_fixes": [],
            "omitted": [{"raw_id": 2, "code": "moan"}, {"raw_id": 4, "code": "hallucination"}],
            "review": [{"raw_id": 1, "ko": "글쎄", "ja": "さあ", "note": "n"}],
            "merge_with_previous": [],
            "register_summary": "",
        }
        token = translator._ACTIVE_RUN.set(
            translator._RunContext(
                sessions=None,
                phase=None,
                segments_by_id={item["id"]: item for item in SEGMENTS},
                direction=pair,
            )
        )
        try:
            expanded, rejected, problems = translator._expand_compact(compact, [0, 1, 2, 4])
        finally:
            translator._ACTIVE_RUN.reset(token)
        result[f"{pair}.expand"] = _digest([expanded, sorted(rejected), problems])
        result[f"{pair}.manual_checks"] = _digest(
            [
                translator._korean_problem(value, pair)
                for value in ("", "정상", "한글", "かな", "(検토)", "[검토]")
            ]
        )
    result["policy"] = _digest(
        [
            (
                policy.should_drop_segment(item),
                policy.rescue_hallucination_reason(item),
                policy.should_drop_segment({**item, "rescue": True}),
                translator._is_generic(item["text"]),
            )
            for item in SEGMENTS
        ]
    )
    return result


EXPECTED: dict[str, str] = {
    "ja-ko.prompt": "778a6157b2b40a09",
    "ja-ko.prompt_full": "ca6807b6fcfc7ac1",
    "ja-ko.repair": "27a2942899c1774e",
    "ja-ko.schema": "26514e41f6f994eb",
    "ja-ko.batch_fingerprint": "4c937ab0745ec5cc",
    "ja-ko.review_fingerprint": "b9a21e9209cc1d69",
    "ja-ko.groups": "c1209203a0cf4c8c",
    "ja-ko.srt": "46baf5c06517006f",
    "ja-ko.polish_prompt": "dd6819723c740114",
    "ja-ko.verify_prompt": "371ffbdbb2465b8f",
    # Deliberately changed by cjk-outro-v2: conversational outro rescue hallucinations
    # must not reuse checkpoints created before the new phrase guard.
    "ja-ko.transcription": "68f6d9a386101b60",
    "ja-ko.transcription_terms": "83635436a55c70c1",
    "ja-ko.files": "cb8dd5d34697af51",
    "ja-ko.config_keys": "b1bcd4aaec16b858",
    "ja-ko.expand": "524b735e09d8ae9d",
    "ja-ko.manual_checks": "2b1da993576f2183",
    "ko-ja.prompt": "4f6de1ad6a2fd8b1",
    "ko-ja.prompt_full": "402a0cbec2110978",
    "ko-ja.repair": "c135d4fe9ec19047",
    "ko-ja.schema": "ea707924b08e5391",
    "ko-ja.batch_fingerprint": "2023b31382c005af",
    "ko-ja.review_fingerprint": "d6d8cf12359630de",
    "ko-ja.groups": "5b6cabbbe165cd74",
    "ko-ja.srt": "8110f84a121c0942",
    "ko-ja.polish_prompt": "22fe267242534142",
    "ko-ja.verify_prompt": "7f7ceb53daae82b1",
    "ko-ja.transcription": "dc7557a2bb93ac9d",
    "ko-ja.transcription_terms": "bea60fbeeb284761",
    "ko-ja.files": "bcb688a2006f6293",
    "ko-ja.config_keys": "9c00061d38d05d8f",
    "ko-ja.expand": "0f3a1debffa00aee",
    "ko-ja.manual_checks": "ae83b729ed5812c6",
    "policy": "8d8f21876eb037f3",
}


class LegacyDirectionCompatTests(unittest.TestCase):
    def test_outputs_match_0_10_1(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            actual = snapshot(Path(directory).resolve())
        self.assertEqual(actual, EXPECTED)

    def test_job_identity_and_state_folder_are_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for pair in PAIRS:
                config = _config(root, pair)
                video_hash = hashlib.sha1(str(config.video_path).encode()).hexdigest()[:8]
                self.assertEqual(
                    JobPaths(config).state_dir,
                    config.output_dir / ".subtitle_job" / "jobs" / f"Title-{video_hash}",
                )
                identity = "\n".join(
                    (str(config.output_dir).casefold(), str(config.video_path).casefold(), "title")
                )
                self.assertEqual(
                    jobs._job_id(config), hashlib.sha256(identity.encode()).hexdigest()[:24]
                )


if __name__ == "__main__":
    unittest.main()
