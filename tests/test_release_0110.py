"""MimiJi 0.11.0: English as a video and subtitle language (six directions)."""

from __future__ import annotations

import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QObject, QSettings
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication

from local_subtitle_tool import jobs, policy, subtitles, transcriber, translator
from local_subtitle_tool.__main__ import build_parser
from local_subtitle_tool.bridge import _UNTRANSLATED_KEYS, AppBridge
from local_subtitle_tool.core import JobConfig, JobPaths
from local_subtitle_tool.i18n import translate as translate_ui
from local_subtitle_tool.jobs import JobRegistry
from local_subtitle_tool.languages import (
    DIRECTIONS,
    LANGUAGES,
    UNTRANSLATED_REASON,
    direction,
    untranslated_english,
)
from local_subtitle_tool.preflight import CheckResult
from local_subtitle_tool.providers import ProviderResult
from local_subtitle_tool.qml_gui import create_engine
from local_subtitle_tool.queue import JobQueue, QueueStoreError

NEW_PAIRS = ("ja-en", "en-ja", "ko-en", "en-ko")
HANGUL = re.compile("[가-힣]")


def make_config(root: Path, pair: str, **extra) -> JobConfig:
    video = root / "movie.mkv"
    video.touch()
    return JobConfig(
        video_path=video,
        code="Title",
        output_dir=root / "out",
        language_pair=pair,
        **extra,
    )


def write_raw(config: JobConfig, lines: list[str], **fields) -> None:
    paths = JobPaths(config)
    paths.state_dir.mkdir(parents=True, exist_ok=True)
    segments = [
        {
            "id": index,
            "start": float(index * 3),
            "end": index * 3 + 2.0,
            "text": text,
            "no_speech_prob": 0.02,
            "avg_logprob": -0.2,
            "compression_ratio": 1.1,
            **fields,
        }
        for index, text in enumerate(lines)
    ]
    paths.raw.write_text(
        json.dumps({"meta": {"duration": 120.0}, "segments": segments}, ensure_ascii=False),
        encoding="utf-8",
    )


def neutral_response(translations: dict[int, str], *, merge=()) -> dict:
    return {
        "translations": [{"raw_id": key, "text": value} for key, value in translations.items()],
        "source_fixes": [],
        "omitted": [],
        "review": [],
        "merge_with_previous": list(merge),
        "register_summary": "",
    }


class NeutralProvider:
    """Answers translation requests from a raw_id table; optionally polishes merges."""

    supports_sessions = False

    def __init__(self, table: dict[int, str], *, merge=(), polished: str | None = None) -> None:
        self.table = table
        self.merge = merge
        self.polished = polished
        self.supports_quality_gate = polished is not None
        self.prompts: list[str] = []
        self.schemas: list[dict] = []

    def status(self) -> CheckResult:
        return CheckResult("fake", True, "ok")

    def run(self, **kwargs) -> ProviderResult:
        prompt = str(kwargs["prompt"])
        self.prompts.append(prompt)
        self.schemas.append(json.loads(Path(kwargs["schema_path"]).read_text("utf-8")))
        if "병합 자막의 문장 경계만 교정" in prompt:
            payload = {
                "groups": [
                    {
                        "raw_ids": [0, 1],
                        "changed": True,
                        "polished_target": self.polished,
                        "note": "",
                    }
                ]
            }
        else:
            data = json.loads(prompt.split("입력 데이터:\n", 1)[1])
            wanted = data["target_raw_ids"]
            payload = neutral_response(
                {raw_id: self.table[raw_id] for raw_id in wanted},
                merge=[raw_id for raw_id in self.merge if raw_id in wanted],
            )
        return ProviderResult(payload=payload, stdout="", stderr="", elapsed_seconds=0.01)


def run_translation(config: JobConfig, provider: NeutralProvider):
    with patch("local_subtitle_tool.translator.get_provider", return_value=provider):
        return translator.translate(config, parallel_batches=1)


class DirectionTests(unittest.TestCase):
    def test_six_directions_between_three_languages(self) -> None:
        self.assertEqual(
            set(DIRECTIONS),
            {f"{a}-{b}" for a in LANGUAGES for b in LANGUAGES if a != b},
        )
        self.assertIsNone(direction("en-ko").residue)
        self.assertTrue(direction("ko-en").residue.search("안녕"))
        self.assertTrue(direction("ja-en").residue.search("こんにちは"))
        self.assertFalse(direction("ja-ko").residue.search("안녕하세요"))

    def test_unknown_direction_is_an_error_not_japanese_to_korean(self) -> None:
        with self.assertRaises(ValueError):
            direction("en-en")
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(ValueError):
            make_config(Path(directory), "zh-ko")
        self.assertEqual(direction(None).key, "ja-ko")

    def test_cli_accepts_every_direction(self) -> None:
        for pair in DIRECTIONS:
            args = build_parser().parse_args(
                ["run", "--video", "a.mp4", "--code", "a", "--output", "o",
                 "--language-pair", pair]
            )
            self.assertEqual(args.language_pair, pair)


class SeparationTests(unittest.TestCase):
    def test_new_directions_never_share_work_or_result_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            configs = {pair: make_config(root, pair) for pair in DIRECTIONS}
            # Ask for the legacy folder first: a cached answer must not leak to others.
            self.assertEqual(
                JobPaths(configs["ja-ko"]).state_dir.name,
                JobPaths(configs["ko-ja"]).state_dir.name,
            )
            for pair in NEW_PAIRS:
                mine = JobPaths(configs[pair])
                for other_pair, other in configs.items():
                    if other_pair == pair:
                        continue
                    theirs = JobPaths(other)
                    self.assertNotEqual(mine.state_dir, theirs.state_dir)
                    self.assertNotEqual(mine.resolutions, theirs.resolutions)
                    self.assertNotEqual(jobs._job_id(configs[pair]), jobs._job_id(other))
                    self.assertFalse(set(mine.final_outputs) & set(theirs.final_outputs))

    def test_new_direction_ignores_a_pre_087_manifest_of_the_same_video(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old = make_config(root, "ja-ko")
            base = old.output_dir / ".subtitle_job"
            base.mkdir(parents=True)
            (base / "manifest.json").write_text(
                json.dumps({"config": old.to_dict()}), encoding="utf-8"
            )
            self.assertEqual(JobPaths(old).state_dir, base)
            self.assertNotEqual(JobPaths(make_config(root, "ja-en")).state_dir, base)

    def test_queue_takes_one_video_once_per_subtitle_language(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            queue = JobQueue(root / "queue.json")
            queue.add(make_config(root, "ja-ko"))
            queue.add(make_config(root, "ja-en"))
            with self.assertRaises(QueueStoreError):
                queue.add(make_config(root, "ja-en"))
            # ko-ja writes the same sidecar names as ja-ko, so it needs its own folder.
            with self.assertRaises(QueueStoreError):
                queue.add(make_config(root, "ko-ja"))
            self.assertEqual(len(JobQueue(root / "queue.json").items), 2)

    def test_second_language_leaves_first_published_set_in_place(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            english = make_config(root, "ja-en")
            korean = make_config(root, "ja-ko")
            write_raw(english, ["こんにちは"])
            write_raw(korean, ["こんにちは"])
            run_translation(english, NeutralProvider({0: "Hello."}))
            self.assertTrue(subtitles.build_and_validate(english).ok)
            translator.save_manual_translation(korean, 0, "こんにちは", "안녕하세요.")
            self.assertEqual(translator.load_resolutions(JobPaths(english)), {})
            decisions = [
                {"raw_id": 0, "action": "translated", "ja_fixed": "こんにちは",
                 "ko": "안녕하세요.", "merge_with_previous": False}
            ]
            JobPaths(korean).decisions.write_text(
                json.dumps({"items": decisions}, ensure_ascii=False), encoding="utf-8"
            )
            self.assertTrue(subtitles.build_and_validate(korean).ok)
            for path in (*JobPaths(english).final_outputs, *JobPaths(korean).final_outputs):
                self.assertTrue(path.is_file(), path.name)


class EnglishPolicyTests(unittest.TestCase):
    @staticmethod
    def line(text: str, **extra) -> dict:
        return {"text": text, "start": 3.0, "end": 5.0, "no_speech_prob": 0.02,
                "rescue": True, **extra}

    def reason(self, text: str) -> str | None:
        return policy.rescue_hallucination_reason(self.line(text), language="en")

    def test_outros_and_credits_are_dropped_from_rescue_text(self) -> None:
        for text in (
            "Thanks for watching!",
            "THANK YOU FOR WATCHING.",
            "Thank you. Please like and subscribe.",
            "Don’t forget to subscribe!",
            "Subtitles by the Amara.org community",
            "Transcription by CastingWords",
        ):
            self.assertEqual(self.reason(text), "generic_phrase", text)

    def test_everyday_speech_needs_silence_evidence(self) -> None:
        for text in ("Thank you.", "Thanks.", "Thank you very much.", "You.", "Bye."):
            self.assertIsNone(self.reason(text), text)
            self.assertFalse(
                policy.should_drop_segment(self.line(text), language="en"), text
            )
        self.assertTrue(
            policy.should_drop_segment(
                self.line("Thank you.", no_speech_prob=0.8), language="en"
            )
        )
        self.assertFalse(translator._is_generic("Thank you.", "en"))
        self.assertTrue(translator._is_generic("Thanks for watching.", "en"))

    def test_matching_respects_whole_words_and_sentences(self) -> None:
        for text in (
            "Thank you for watching my dog.",
            "Subtitles are used by many people.",
            "We should subscribe to that idea.",
        ):
            self.assertIsNone(self.reason(text), text)

    def test_short_repeats_are_speech_and_long_loops_are_not(self) -> None:
        self.assertIsNone(self.reason("I don't know, I don't know, I don't know."))
        loop = "I am going to the store. " * 3
        self.assertEqual(self.reason(loop), "repetition")

    def test_rescue_duplicates_compare_whole_words(self) -> None:
        def line(text: str) -> dict:
            return {"text": text, "start": 10.0, "end": 11.0, "no_speech_prob": 0.1,
                    "avg_logprob": -0.2, "compression_ratio": 1.0}

        kept = [{**line("Where did he go"), "start": 11.5, "end": 12.5}]
        self.assertEqual(
            transcriber._rescue_reject_reason(line("where did he go?"), kept, (), "en"),
            "duplicate",
        )
        kept = [{**line("I know it"), "start": 11.5, "end": 12.5}]
        self.assertIsNone(
            transcriber._rescue_reject_reason(line("I know items"), kept, (), "en")
        )

    def test_english_rules_version_only_english_transcriptions(self) -> None:
        before = {code: transcriber._settings_fingerprint(language=code) for code in LANGUAGES}
        with patch.object(transcriber, "ENGLISH_POLICY_VERSION", "en-test"):
            after = {
                code: transcriber._settings_fingerprint(language=code) for code in LANGUAGES
            }
        self.assertEqual(before["ja"], after["ja"])
        self.assertEqual(before["ko"], after["ko"])
        self.assertNotEqual(before["en"], after["en"])


class EnglishSubtitleTests(unittest.TestCase):
    def test_english_wraps_between_words_into_at_most_two_lines(self) -> None:
        text = "I went to the store yesterday, and I bought some milk for my family."
        wrapped = subtitles._wrap_english(text)
        self.assertEqual(wrapped.count("\n"), 1)
        self.assertEqual(wrapped.replace("\n", " "), text)
        self.assertTrue(all(len(part) <= 42 for part in wrapped.split("\n")))
        self.assertEqual(subtitles._wrap_english("Short  line."), "Short line.")
        very_long = "word " * 40
        self.assertEqual(subtitles._wrap_english(very_long).count("\n"), 1)

    def test_merged_lines_use_each_languages_joiner(self) -> None:
        segments = [{"id": 0, "start": 0.0, "end": 1.0}, {"id": 1, "start": 1.0, "end": 2.0}]

        def joined(pair: str, source: tuple[str, str], target: tuple[str, str]):
            decisions = [
                {"raw_id": index, "action": "translated", "ja_fixed": source[index],
                 "ko": target[index], "merge_with_previous": bool(index)}
                for index in (0, 1)
            ]
            group = subtitles.group_translated_decisions(
                segments, decisions, language_pair=pair
            )[0]
            return group["source_text"], group["initial_target"]

        self.assertEqual(
            joined("en-ko", ("I went", "to bed"), ("나는", "잤어")),
            ("I went to bed", "나는 잤어"),
        )
        self.assertEqual(
            joined("en-ja", ("I went", "to bed"), ("私は", "寝た")),
            ("I went to bed", "私は寝た"),
        )
        self.assertEqual(
            joined("ja-en", ("私は", "寝た"), ("I went", "to bed")),
            ("私は寝た", "I went to bed"),
        )

    def test_good_night_is_valid_when_the_source_is_english(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cue = "1\n00:00:01,000 --> 00:00:02,000\n{}\n"
            (root / "s.srt").write_text(cue.format("Good night."), encoding="utf-8")
            (root / "t.srt").write_text(cue.format("잘 자."), encoding="utf-8")
            result = subtitles.validate_srt_pair(
                root / "s.srt", root / "t.srt", language_pair="en-ko"
            )
            self.assertTrue(result.ok, result.to_dict())

    def test_source_script_left_in_english_still_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cue = "1\n00:00:01,000 --> 00:00:02,000\n{}\n"
            (root / "s.srt").write_text(cue.format("안녕"), encoding="utf-8")
            (root / "t.srt").write_text(cue.format("Hello 안녕"), encoding="utf-8")
            result = subtitles.validate_srt_pair(
                root / "s.srt", root / "t.srt", language_pair="ko-en"
            )
            self.assertFalse(result.ok)


class EnglishTranslationTests(unittest.TestCase):
    def test_new_directions_use_neutral_keys_and_numbered_rules(self) -> None:
        segment = {"id": 0, "start": 0.0, "end": 1.0, "text": "x", "avg_logprob": -0.9}
        for pair in NEW_PAIRS:
            spec = direction(pair)
            prompt = translator._make_prompt(
                code="t", all_segments=[segment], target_ids=[0], context_size=0,
                direction=pair, terms=["MimiJi"],
                previous_review={0: {"ja_fixed": "a", "ko": "b", "reason": "c"}},
            )
            head, _, data = prompt.partition("입력 데이터:\n")
            self.assertTrue(
                head.startswith(f"귀하는 {spec.source_name} 음성 인식 결과를"), pair
            )
            for number in range(1, 16):
                self.assertIn(f"\n{number}. ", head, f"{pair} rule {number}")
            self.assertNotIn("ja_fix", prompt)
            self.assertNotIn("ko_fix", prompt)
            payload = json.loads(data)
            self.assertIn("source_fix_required_raw_ids", payload)
            self.assertEqual(
                set(payload["previous_review"][0]),
                {"raw_id", "source_fixed", "translation", "reason"},
            )
            schema = translator._schema_for(pair)
            self.assertIn("source_fixes", schema["required"])
            for name in ("translations", "source_fixes", "review"):
                item = schema["properties"][name]["items"]
                self.assertIn("text", item["required"])
                self.assertEqual(set(item["required"]), set(item["properties"]))
        self.assertIn("ja_fixes", translator.TRANSLATION_SCHEMA["properties"])

    def test_english_vocal_sounds_are_not_answers(self) -> None:
        for text in ("Mm.", "Ahh...", "Oh!", "Umm, uh.", "Haha", "Hmm?", "..."):
            self.assertTrue(translator._is_vocalization(text, "en"), text)
        for text in ("Uh-huh.", "Mm-hmm.", "Huh?", "No.", "Oh no.", "He ran.", "A house."):
            self.assertFalse(translator._is_vocalization(text, "en"), text)

    def test_untranslated_english_suspicion(self) -> None:
        source = "I think we should go home now before it gets dark."
        self.assertTrue(untranslated_english(source, "I think we should go", "ko"))
        self.assertTrue(
            untranslated_english(source, "음 we should go home now before 그래", "ko")
        )
        self.assertFalse(
            untranslated_english(
                "I used GPT and YouTube on my MacBook.",
                "GPT랑 YouTube를 MacBook에서 썼어.",
                "ko",
            )
        )
        self.assertFalse(untranslated_english("Okay.", "OK.", "ja"))
        self.assertFalse(
            untranslated_english(
                "Play The Dark Side Of The Moon.",
                "The Dark Side Of The Moon",
                "ko",
                ["The Dark Side Of The Moon"],
            )
        )
        self.assertFalse(untranslated_english(source, "I think we should go", "en"))

    def test_english_video_to_korean_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config = make_config(Path(directory), "en-ko")
            write_raw(config, ["Good night.", "I used GPT on my MacBook."])
            provider = NeutralProvider({0: "잘 자.", 1: "MacBook에서 GPT를 썼어."})
            decisions = run_translation(config, provider)
            self.assertEqual([item["action"] for item in decisions], ["translated"] * 2)
            self.assertIn("source_fixes", provider.schemas[0]["required"])
            self.assertTrue(subtitles.build_and_validate(config).ok)
            paths = JobPaths(config)
            self.assertEqual(paths.ko_srt.name, "Title_en-ko_final_ko.srt")
            self.assertEqual(paths.ja_srt.name, "Title_en-ko_resegmented_en.srt")
            self.assertIn("I used GPT on my MacBook.", paths.ja_srt.read_text("utf-8-sig"))
            self.assertIn("잘 자.", paths.ko_srt.read_text("utf-8-sig"))
            header = paths.review_tsv.read_text("utf-8").splitlines()[0]
            self.assertIn("translation", header)

    def test_untranslated_line_waits_for_the_user(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config = make_config(Path(directory), "en-ko")
            english = "I think we should go home now."
            write_raw(config, [english])
            with self.assertRaises(translator.TranslationReviewRequired):
                run_translation(config, NeutralProvider({0: english}))
            item = translator.pending_review_items(config)[0]
            self.assertEqual(item["kind"], "review")
            self.assertEqual(item["reason"], UNTRANSLATED_REASON)
            self.assertFalse(item["auto_accept_safe"])
            # The user may still accept it deliberately (a title, a quotation).
            accepted, skipped = translator.accept_model_translations(config)
            self.assertEqual((accepted, skipped), (1, []))
            run_translation(config, NeutralProvider({0: english}))
            self.assertTrue(subtitles.build_and_validate(config).ok)

    def test_merge_polish_checks_new_directions(self) -> None:
        cases = {
            # An English source has no residue pattern: English must still be caught.
            "en-ko": (["I went to the", "store with my friend"], ["친구랑", "가게에 갔어"],
                      "I went to the store with my friend"),
            "ko-en": (["친구랑", "가게에 갔어"], ["I went to the", "store with a friend"],
                      "I went to the store with 친구"),
        }
        for pair, (source, target, bad_polish) in cases.items():
            with tempfile.TemporaryDirectory() as directory:
                config = make_config(Path(directory), pair)
                write_raw(config, source)
                provider = NeutralProvider(
                    dict(enumerate(target)), merge=[1], polished=bad_polish
                )
                run_translation(config, provider)
                record = json.loads(
                    JobPaths(config).merged_cue_polish.read_text("utf-8")
                )["records"][0]
                self.assertEqual(record["status"], "rejected", pair)
                self.assertNotIn("〜って話", provider.prompts[-1], pair)

    def test_manual_input_messages_name_both_languages(self) -> None:
        message = translator._korean_problem("Hello 안녕", "ko-en")
        self.assertEqual(message, "영어 번역에 한국어 문자가 남아 있습니다.")
        self.assertIsNone(translator._korean_problem("GPT를 썼어", "en-ko"))
        for text in (
            message,
            translator._korean_problem("", "ja-en"),
            translator._korean_problem("[검토] hi", "ja-en"),
            "raw_id 3의 text에 일본어 문자가 남아 있습니다.",
            "raw_id 3는 인식 신뢰도가 낮아 source_fixes에 보정문이 필요합니다.",
            "지원하지 않는 언어 방향입니다: zh-ko",
            UNTRANSLATED_REASON,
            *(item.name for item in LANGUAGES.values()),
            *(item.label for item in DIRECTIONS.values()),
        ):
            self.assertIsNone(HANGUL.search(translate_ui(text, "ja")), text)


class BridgeEnglishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        QQuickStyle.setStyle("Basic")
        cls.app = QApplication.instance() or QApplication([])

    def bridge(self, root: Path, **settings_values) -> AppBridge:
        settings = QSettings(str(root / "s.ini"), QSettings.Format.IniFormat)
        for key, value in settings_values.items():
            settings.setValue(key.replace("__", "/"), value)
        return AppBridge(
            settings=settings, registry=JobRegistry(root / "registry"), auto_diagnose=False
        )

    def test_choosing_the_other_boxes_language_swaps(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            bridge = self.bridge(Path(directory))
            bridge.formSourceLanguage = "en"
            self.assertEqual(bridge.languagePair, "en-ko")
            bridge.formTargetLanguage = "en"
            self.assertEqual(bridge.languagePair, "ko-en")
            bridge.formSourceLanguage = "en"
            self.assertEqual(bridge.languagePair, "en-ko")
            bridge.formSourceLanguage = "xx"
            self.assertEqual(bridge.languagePair, "en-ko")

    def test_new_job_screen_boxes_follow_the_chosen_languages(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            bridge = self.bridge(Path(directory))
            engine = create_engine(bridge)
            window = engine.rootObjects()[0]
            source = window.findChild(QObject, "sourceLanguageBox")
            target = window.findChild(QObject, "targetLanguageBox")
            self.assertIsNotNone(source)
            self.assertIsNotNone(target)

            def shown() -> tuple[str, str]:
                QCoreApplication.processEvents()
                return source.property("currentText"), target.property("currentText")

            self.assertEqual(shown(), ("일본어", "한국어"))
            bridge.formTargetLanguage = "en"
            self.assertEqual(shown(), ("일본어", "영어"))
            bridge.formSourceLanguage = "en"
            self.assertEqual(shown(), ("영어", "일본어"))
            bridge.uiLanguage = "ja"
            self.assertEqual(shown(), ("英語", "日本語"))
            del engine

    def test_japanese_screen_has_no_korean_for_english_directions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bridge = self.bridge(root, ui__language="ja")
            bridge._queue.add(make_config(root, "ja-en"))
            bridge._registry.upsert(make_config(root, "en-ko"))
            bridge.refreshJobs()
            bridge._review_items = [
                {"raw_id": 0, "kind": "review", "reason": UNTRANSLATED_REASON}
            ]
            meta = bridge.metaObject()
            names = [
                meta.property(index).name()
                for index in range(meta.propertyOffset(), meta.propertyCount())
            ]
            found: set[tuple[str, str]] = set()

            def walk(name: str, value: object, key: str | None = None) -> None:
                if isinstance(value, str):
                    untranslated = key in _UNTRANSLATED_KEYS and value != UNTRANSLATED_REASON
                    if not untranslated and HANGUL.search(value):
                        found.add((name, value))
                elif isinstance(value, dict):
                    for item_key, item in value.items():
                        walk(name, item, item_key)
                elif isinstance(value, (list, tuple)):
                    for item in value:
                        walk(name, item, key)

            for pair in NEW_PAIRS:
                bridge.languagePair = pair
                for name in names:
                    walk(name, getattr(bridge, name))
            self.assertEqual(sorted(found), [])
            self.assertEqual(bridge.queueItems[0]["direction_label"], "日本語 → 英語")
            self.assertEqual(bridge.jobs[0]["direction_label"], "英語 → 韓国語")

    def test_retry_notice_translates_the_apps_own_review_note(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            bridge = self.bridge(Path(directory), ui__language="ja")
            notices: list[str] = []
            bridge.notification.connect(notices.append)
            with patch.object(bridge, "loadReviewItems"):
                bridge._finish_operation(
                    "review_retry", {"action": "review", "reason": UNTRANSLATED_REASON}, None
                )
            self.assertEqual(len(notices), 1)
            self.assertIsNone(HANGUL.search(notices[0]), notices[0])

    def test_review_drafts_are_kept_per_subtitle_language(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bridge = self.bridge(root)
            keys = []
            for pair in ("ja-ko", "ja-en"):
                bridge._review_config = make_config(root, pair)
                keys.append(bridge.reviewJobKey)
            self.assertEqual(len(set(keys)), 2)
            self.assertEqual(keys[0], f"{(root / 'out').resolve()}|Title")


if __name__ == "__main__":
    unittest.main()
